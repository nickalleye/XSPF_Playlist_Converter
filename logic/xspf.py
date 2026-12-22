"""Reading and writing XSPF playlists."""

from __future__ import annotations

import re
from pathlib import Path

from .paths import convert_location
from .profiles import Profile

_LOCATION_RE = re.compile(r"<location>(.*?)</location>", re.DOTALL)


def convert_xspf_text(text: str, profile: Profile) -> str:
    """Convert all <location> entries in XSPF text."""
    def repl(match: re.Match[str]) -> str:
        return f"<location>{convert_location(match.group(1), profile)}</location>"

    return _LOCATION_RE.sub(repl, text)


def convert_xspf_file(in_path: Path, out_path: Path, profile: Profile) -> None:
    """Read an XSPF file, convert it, and save the result."""
    text = in_path.read_text(encoding="utf-8")
    result = convert_xspf_text(text, profile)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(result, encoding="utf-8")
