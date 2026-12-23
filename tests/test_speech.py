"""Speech where mlx-whisper isn't installed: it is a dependency on Apple silicon only."""

import sys

import pytest

from learn import speech
from learn.speech import whisper  # the real one: conftest stubs speech.whisper
from test_api import call, first_question, transcribe, wav  # noqa: F401  (call: a fixture)

MISSING = {
    "error": "spoken answers need an Apple silicon Mac: mlx-whisper isn't installed"
}


@pytest.fixture(autouse=True)
def not_installed(monkeypatch):
    monkeypatch.setattr(speech, "whisper", whisper)
    for name in ("mlx_whisper", "mlx_whisper.tokenizer"):
        monkeypatch.setitem(sys.modules, name, None)  # importing it now fails


def test_a_spoken_answer_says_why_it_cannot_be_transcribed(call):  # noqa: F811
    step = first_question(call)
    assert transcribe(call, step["step_id"], wav()) == (502, MISSING)
    # A word to look up has no vocabulary prompt, so it reaches the model's own import.
    assert call("POST", "/transcribe", wav(), {"Content-Type": "audio/wav"}) == (
        502,
        MISSING,
    )


def test_serve_starts_with_one_line_instead_of_a_traceback(capsys):
    speech.warm().join()
    assert capsys.readouterr().err == MISSING["error"] + "\n"
