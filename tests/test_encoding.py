"""Windows defaults text I/O to cp1252, so every text read, write, or pipe names UTF-8 (#48)."""
import ast
from pathlib import Path

import learn

SRC = Path(learn.__file__).parent
TEXT_IO = {"read_text", "write_text"}


def bare_text_io():
    for path in sorted(SRC.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            kwargs = {k.arg: k.value for k in node.keywords}
            name = getattr(node.func, "attr", getattr(node.func, "id", None))
            text_pipe = isinstance(kwargs.get("text"), ast.Constant) and kwargs["text"].value is True
            if (name in TEXT_IO or text_pipe) and "encoding" not in kwargs:
                yield f"{path.name}:{node.lineno} {name}"


def test_text_io_always_names_its_encoding():
    assert list(bare_text_io()) == []
