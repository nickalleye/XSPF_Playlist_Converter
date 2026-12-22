#!/usr/bin/env python3
"""
XSPF converter: Linux (Strawberry) paths -> Windows (AIMP, drive M:) paths.

Usage (from any directory):
    python3 logic/convert_xspf_win.py input.xspf [output.xspf]
    python3 -m logic.convert_xspf_win input.xspf [output.xspf]

If output is omitted, the result is saved to userdata/<name>_windows.xspf.
"""

from __future__ import annotations

import sys
from pathlib import Path

# allow running both as `python3 logic/convert_xspf_win.py` and `-m logic.convert_xspf_win`
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from logic.config import ensure_userdata_dir
from logic.console import configure_stdout, safe_print
from logic.settings import default_output_path, registry
from logic.xspf import convert_xspf_file


def main(argv: list[str]) -> int:
    configure_stdout()
    ensure_userdata_dir()
    if len(argv) not in (2, 3):
        safe_print("Usage: python3 logic/convert_xspf_win.py input.xspf [output.xspf]")
        return 1

    in_path = Path(argv[1])
    if not in_path.exists():
        safe_print(f"File not found: {in_path}")
        return 1

    profile = registry().get("windows")
    out_path = Path(argv[2]) if len(argv) == 3 else default_output_path(in_path, profile.name)
    convert_xspf_file(in_path, out_path, profile)
    safe_print(f"Done: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
