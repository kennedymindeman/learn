"""The gate in front of Whisper: voices reach it and steady noise doesn't. The model is faked."""

import array

import numpy as np
import pytest
from test_api import FIXTURES, segment, wav

from learn import speech

RATE = speech.RATE


def at(level, x):
    """`x` scaled to an RMS of `level` dBFS."""
    return x * 32768 * 10 ** (level / 20) / np.sqrt(np.mean(x**2))


def noise(kind, seconds=2.0):
    """Synthetic steady noise, the same on every run: a sine by its pitch in Hz, noise by its
    color, or a fan (120 Hz hum with harmonics that swells slowly, over pink noise)."""
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    if isinstance(kind, int):
        return np.sin(2 * np.pi * kind * t)
    if kind == "fan":
        hum = sum(np.sin(2 * np.pi * 120 * k * t + k) / k for k in range(1, 9))
        return at(-20, hum * (1 + 0.15 * np.sin(2 * np.pi * 1.7 * t))) + at(
            -23, noise("pink", seconds)
        )
    tilt = {"white": 0, "pink": 0.5, "brown": 1}[kind]  # amplitude falls as 1/f**tilt
    spectrum = np.fft.rfft(np.random.default_rng(9).standard_normal(n))
    hz = np.fft.rfftfreq(n, 1 / RATE)
    spectrum[hz < 20] = 0
    spectrum[hz >= 20] /= hz[hz >= 20] ** tilt
    return np.fft.irfft(spectrum, n)


def talk(seconds=2.5):
    return np.array(speech.pcm(wav(seconds)), dtype=float)


def clip(*parts):
    """The parts one after another, as the WAV the app would send."""
    samples = np.clip(np.concatenate(parts), -32768, 32767).astype("<i2").tobytes()
    header = wav(0)
    return (
        header[:4]
        + (36 + len(samples)).to_bytes(4, "little")
        + header[8:40]
        + len(samples).to_bytes(4, "little")
        + samples
    )


@pytest.fixture
def hear(conn, monkeypatch):
    """Transcribe audio with Whisper faked to return `segments`; None if it never ran."""

    def hear(audio, *segments):
        ran = []
        monkeypatch.setattr(
            speech, "whisper", lambda samples, prompt: ran.append(1) or list(segments)
        )
        text = speech.transcribe(conn, None, audio)
        assert ran or text == ""
        return text if ran else None

    return hear


def test_the_tone_whisper_heard_words_in_never_reaches_it(hear):
    tone = (FIXTURES / "avaudiofile-tone.wav").read_bytes()
    assert hear(tone, segment(" with the second also the different thing.")) is None


# Some noise does get through, because one wrong detection is enough: pure sines at 170 to 210 Hz
# from about -15 dBFS, some hums with harmonics, and a few recorded fans.
@pytest.mark.parametrize("level", [-30, -20, -10])
@pytest.mark.parametrize(
    "kind", [60, 120, 220, 440, 1000, 3000, "white", "pink", "brown", "fan"]
)
def test_steady_noise_never_reaches_whisper(hear, kind, level):
    audio = clip(at(level, noise(kind)))
    assert speech.spoken(
        speech.loud_frames(speech.pcm(audio))
    )  # loud enough to be speech
    assert hear(audio, segment(" Thank you.")) is None


@pytest.mark.parametrize("ratio", [20, 10, 5, 0])
@pytest.mark.parametrize("kind", [220, "white", "pink", "brown", "fan"])
def test_speech_over_noise_is_kept(hear, kind, ratio):
    """The voice `ratio` dB above the noise, down to equally loud."""
    audio = clip(at(-26, talk()) + at(-26 - ratio, noise(kind, 2.5)))
    assert (
        hear(
            audio,
            segment(" Calls look", end=1.2),
            segment(" it up.", start=1.2, end=2.5),
        )
        == "Calls look it up."
    )


@pytest.mark.parametrize("level", [-20, -30])  # the loudness gate starts at -40
def test_a_fifth_of_a_second_of_speech_is_kept(hear, level):
    """Wherever it is cut from, even a piece of a word the detector alone would miss."""
    hush, said, tried = np.zeros(RATE // 2), talk(), 0
    for start in range(0, len(said) - RATE // 5, RATE // 10):
        audio = clip(hush, at(level, said[start : start + RATE // 5]), hush)
        if speech.spoken(speech.loud_frames(speech.pcm(audio))):
            tried += 1
            assert hear(audio, segment(" No.", end=1.2)) == "No.", start
    assert tried >= 5


def test_a_segment_over_noise_after_the_answer_is_dropped(hear):
    audio = clip(at(-26, talk()), at(-26, noise("fan", 3.0)))
    assert (
        hear(
            audio,
            segment(" Calls look it up.", end=2.5),
            segment(" Thank you.", start=3.0, end=5.5),
        )
        == "Calls look it up."
    )
