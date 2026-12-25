"""Speech where mlx-whisper isn't installed: it is a dependency on Apple silicon only."""

import sys

import pytest

from learn import speech
from learn.speech import whisper  # the real one: conftest stubs speech.whisper
from test_api import call, first_question, transcribe, wav  # noqa: F401  (call: a fixture)

MISSING = {
    "error": "spoken answers need an Apple silicon Mac: mlx-whisper isn't installed"
}


class Absent:
    """Fails an import of mlx_whisper as Python does where it isn't installed."""

    def find_spec(self, name, path=None, target=None):
        if name == "mlx_whisper":
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)


@pytest.fixture(autouse=True)
def absent(monkeypatch):
    monkeypatch.setattr(speech, "whisper", whisper)
    for name in [m for m in sys.modules if m.split(".")[0] == "mlx_whisper"]:
        monkeypatch.delitem(sys.modules, name)
    finder = Absent()
    monkeypatch.setattr(sys, "meta_path", [finder, *sys.meta_path])
    return finder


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


@pytest.fixture
def broken(monkeypatch, tmp_path, absent):
    """mlx-whisper is there, but a module it needs isn't."""
    package = tmp_path / "mlx_whisper"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "tokenizer.py").write_text("import a_missing_part")
    sys.meta_path.remove(absent)
    monkeypatch.syspath_prepend(tmp_path)
    yield package
    sys.modules.pop("mlx_whisper", None)


def test_a_broken_install_is_not_called_a_missing_one(broken):
    with pytest.raises(ModuleNotFoundError, match="a_missing_part"):
        speech.vocabulary("a prompt", ["a card"], "an answer")
    sys.modules.pop("mlx_whisper", None)
    (broken / "__init__.py").write_text("import a_missing_part")
    with pytest.raises(ModuleNotFoundError, match="a_missing_part"):
        whisper([], "")
