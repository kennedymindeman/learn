"""Spoken answers to text with Whisper (Apple silicon), behind a silence and noise gate (#30, #9).

Whisper invents text on silence ("You", "Thank you.") and on steady noise, so audio that is
quiet or holds no voice never reaches it, and segments it marks as likely invented are dropped
from what it returns."""

import array
import math
import re
import struct
import sys
import threading

from learn import llm, reading, store

MODEL = "mlx-community/whisper-large-v3-turbo"
RATE = 16000  # the app records 16 kHz mono 16-bit WAV
FRAMES_PER_S = 50
FRAME = RATE // FRAMES_PER_S  # 20 ms
SPEECH_RMS = 300  # a frame this loud (about -40 dBFS) may be speech; room noise isn't
MIN_VOICE = 0.5  # the voice detector's own threshold for a chunk that is speech
VOICE_PAD = 0.2  # seconds kept on each side of one: it hears a word's edges late
MIN_STEADY = 0.5  # seconds; a shorter burst is no fan, and the detector can miss
# a word that short, so it goes to Whisper unchecked
MIN_SPEECH = 0.2  # seconds of loud frames near a voice before Whisper hears it,
# or a segment of what it wrote is kept
MAX_NO_SPEECH = 0.6  # Whisper's own thresholds for a segment it likely invented:
MIN_LOGPROB = -1.0  # no speech counts only when it is also unsure of the words
MAX_COMPRESSION = 2.4  # a looping repeat compresses well
MAX_PROMPT_TOKENS = 223  # Whisper keeps only the last 223 tokens of a prompt

_lock = (
    threading.Lock()
)  # one transcription at a time: the model is big and not reentrant


def whisper(samples: array.array, prompt: str) -> list[dict]:
    """The only call into the model, which loads on first use; mlx_whisper keeps it loaded.
    Returns Whisper's segments: text, no_speech_prob, compression_ratio."""
    import mlx_whisper
    import numpy as np

    audio = np.frombuffer(samples, dtype=np.int16).astype(np.float32) / 32768
    with _lock:
        return mlx_whisper.transcribe(
            audio, path_or_hf_repo=MODEL, language="en", initial_prompt=prompt or None
        )["segments"]


def warm() -> threading.Thread:
    """Load the model in the background as the service starts, so the first spoken answer
    after a restart doesn't wait about 20 s for it (#115). A second of silence goes through
    the same call the transcribe routes use, so it fills the cache they read. A failure
    (no model, no network) ends only this thread: its traceback goes to the log."""
    thread = threading.Thread(
        target=whisper,
        args=(array.array("h", bytes(2 * RATE)), ""),
        name="whisper-warm",
        daemon=True,
    )
    thread.start()
    return thread


PCM_GUID_TAIL = bytes.fromhex(
    "000010008000 00aa00389b71"
)  # KSDATAFORMAT_SUBTYPE_* past its tag


def pcm(wav: bytes) -> array.array:
    """The samples of a 16 kHz mono 16-bit PCM WAV, plain or WAVE_FORMAT_EXTENSIBLE.
    Other chunks (Apple writes JUNK and FLLR) are skipped."""
    if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    fmt = data = None
    pos = 12
    while pos + 8 <= len(wav):
        cid, size = wav[pos : pos + 4], int.from_bytes(wav[pos + 4 : pos + 8], "little")
        if cid == b"fmt ":
            fmt = wav[pos + 8 : pos + 8 + size]
        elif cid == b"data":
            data = wav[pos + 8 : pos + 8 + size]
            break
        pos += 8 + size + size % 2  # chunks are padded to an even length
    if fmt is None or data is None or len(fmt) < 16:
        raise ValueError("not a WAV file: no fmt or data chunk")
    tag, channels, rate, _, _, bits = struct.unpack("<HHIIHH", fmt[:16])
    if tag == 0xFFFE and len(fmt) >= 40 and fmt[28:40] == PCM_GUID_TAIL:
        tag = int.from_bytes(
            fmt[24:28], "little"
        )  # the subformat GUID leads with its tag
    if (tag, channels, rate, bits) != (1, 1, RATE, 16):
        raise ValueError("send 16 kHz mono 16-bit PCM WAV")
    samples = array.array("h", data[: len(data) // 2 * 2])
    if sys.byteorder == "big":  # WAV is little-endian
        samples.byteswap()
    return samples


def loud_frames(samples: array.array) -> list[bool]:
    """Per 20 ms frame: is it loud enough to be speech?"""
    return [
        sum(x * x for x in samples[i : i + FRAME]) > SPEECH_RMS**2 * FRAME
        for i in range(0, len(samples) - FRAME + 1, FRAME)
    ]


def voiced_frames(samples: array.array) -> list[bool]:
    """Per 20 ms frame: is it loud, and within VOICE_PAD of a voice? A fan or a tone is loud
    all through, but Silero's voice detector hears nobody in it. A short burst counts whole."""
    frames = loud_frames(samples)
    if not spoken(frames):
        return frames  # too quiet for Whisper already
    first, last = frames.index(True), len(frames) - 1 - frames[::-1].index(True)
    if last - first + 1 < MIN_STEADY * FRAMES_PER_S:
        return frames
    from pysilero_vad import SileroVoiceActivityDetector

    voice = SileroVoiceActivityDetector()  # it remembers what it heard, so one per clip
    size = voice.chunk_samples()
    near = set()
    for i in range(0, len(samples), size):
        chunk = samples[i : i + size].tobytes().ljust(voice.chunk_bytes(), b"\0")
        if voice(chunk) > MIN_VOICE:
            near.update(
                range(
                    math.floor((i / RATE - VOICE_PAD) * FRAMES_PER_S),
                    math.ceil(((i + size) / RATE + VOICE_PAD) * FRAMES_PER_S),
                )
            )
    return [loud and i in near for i, loud in enumerate(frames)]


def spoken(said: list[bool], start: float = 0, end: float = math.inf) -> bool:
    """Whether the span from `start` to `end` seconds holds enough frames of speech."""
    span = said[
        math.ceil(start * FRAMES_PER_S) : None
        if end == math.inf
        else math.floor(end * FRAMES_PER_S)
    ]  # whole frames inside the span
    return sum(span) >= MIN_SPEECH * FRAMES_PER_S


def _parts(text):
    """Its words, split at any non-word character or underscore, lowercased."""
    return re.findall(r"[^\W_]+", text.lower())


def _root(word):
    """What other forms of a word start with: less any trailing s, e, i and y ("cop" for
    copy and copies, "lookup" for lookups), keeping 3 letters."""
    return word.rstrip("seiy") if len(word.rstrip("seiy")) >= 3 else word[:3]


def vocabulary(prompt: str, cards: list[str], answer: str) -> str:
    """The question's prompt, then its item's explanation cards, as Whisper's prompt. A card
    word holding a form of a word of the reference answer that the question doesn't use is
    left out ("os.dup2(w," for dup2, "makes" and "copies" for make a copy), so the prompt
    can't steer a mumble into the right answer. An answer word under 3 letters leaves
    nothing out, and it may leave out more than it must. Punctuation stays: Whisper copies
    the prompt's style."""
    roots = tuple(
        {_root(w) for w in set(_parts(answer)) - set(_parts(prompt)) if len(w) >= 3}
    )
    from mlx_whisper.tokenizer import (
        get_tokenizer,  # the tokenizer only: no model loads
    )

    tokens = get_tokenizer(True, num_languages=100).encode
    words = prompt.split() + [
        w
        for w in " ".join(cards).split()
        if not any(p.startswith(roots) for p in _parts(w))
    ]
    kept, used = [], 0
    for w in words:  # each word encodes alone: Whisper's tokenizer splits at spaces
        used += len(tokens(" " + w))
        if used > MAX_PROMPT_TOKENS:
            break
        kept.append(w)
    return " ".join(kept)


def _card(conn, step_id: int):
    """The card a question step asks, as he sees it, for its vocabulary prompt."""
    step = conn.execute("SELECT * FROM steps WHERE id = ?", (step_id,)).fetchone()
    if step is None:
        raise KeyError(step_id)
    if (
        step["done_at"] and not step["served_at"]
    ):  # session.TAKEN_BACK: refused like a submit
        raise LookupError("no open question with that id")
    only = "only a free-recall or exact question takes a spoken answer"
    if step["kind"] != "question" or step["body"]:  # body: a guess
        raise ValueError(only)
    card = store.get_card(conn, step["card_id"])
    if card is None:
        raise KeyError(step_id)
    # A book card as he sees it; a guess whose answer is held doesn't steer Whisper to it.
    card = dict(reading.shown(conn, card)) | (
        {"answer": ""} if reading.held(conn, step) else {}
    )
    if card["kind"] == "mc":
        raise ValueError(only)
    return card


def transcribe(conn, step_id: int | None, wav: bytes) -> str:
    """What he said in answer to a question step, or with no step (a word to look up,
    with no vocabulary prompt); "" when he said nothing."""
    card = None if step_id is None else _card(conn, step_id)
    samples = pcm(wav)
    voiced = voiced_frames(samples)
    if not spoken(voiced):
        return ""
    cards = (
        [
            r[0]
            for r in conn.execute(
                "SELECT body FROM steps WHERE item_id = ? AND kind = 'explain' GROUP BY body"
                " ORDER BY MIN(pos)",
                (card["item_id"],),
            )
        ]
        if card and card["item_id"]
        else []
    )
    try:
        segments = whisper(
            samples, card and vocabulary(card["prompt"], cards, card["answer"]) or ""
        )
    except Exception as e:
        raise llm.Unavailable("transcription failed; try again") from e
    # A segment over a pause, or over noise alone, is Whisper's invention, however sure it is.
    return " ".join(
        s["text"].strip()
        for s in segments
        if not (s["no_speech_prob"] > MAX_NO_SPEECH and s["avg_logprob"] < MIN_LOGPROB)
        and s["compression_ratio"] <= MAX_COMPRESSION
        and spoken(voiced, s["start"], s["end"])
        and s["text"].strip()
    )
