#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Print "VERSION BUILD" for pyproject.toml's version (learn#89).

The build number is major × 10000 + minor × 100 + patch, so 0.2.0 is build 200 and the
version is the only number anyone bumps. Given a last-upload file (line 1 commit, line 2
build), exit 1 unless the build is above line 2.
"""

import re
import sys
import tomllib
from pathlib import Path

version = tomllib.loads((Path(__file__).parents[2] / "pyproject.toml").read_text())[
    "project"
]["version"]
m = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d?)\.(0|[1-9]\d?)", version)
if not m:
    sys.exit(
        f"pyproject.toml version {version!r} is not major.minor.patch with minor and patch 99 or less"
    )
build = int(m[1]) * 10000 + int(m[2]) * 100 + int(m[3])

if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
    lines = Path(sys.argv[1]).read_text().splitlines()
    last = lines[1].strip() if len(lines) > 1 else ""
    if not last.isdigit():
        sys.exit(
            f"Line 2 of {sys.argv[1]} should be the last upload's build number, not {last!r}. "
            "Fix it from App Store Connect's latest build before uploading."
        )
    if build <= int(last):
        sys.exit(
            f"Build {build} ({version}) is not above the last upload's {last} "
            f"(line 2 of {sys.argv[1]}). Bump pyproject.toml's version and commit it."
        )
print(version, build)
