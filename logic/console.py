"""Console helpers that stay safe on unusual locales.

Non-ASCII file names (Swedish, Cyrillic, CJK, ...) must not crash output when
stdout uses a narrow encoding (cp1252, cp866, ...). We print with
``errors="replace"`` so unexpected characters degrade gracefully instead of
raising ``UnicodeEncodeError``.
"""

from __future__ import annotations

import sys
from typing import TextIO


def configure_stdout() -> None:
    """Make stdout/stderr tolerant of non-encodable characters."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")


def safe_print(
    *args: object,
    sep: str | None = " ",
    end: str | None = "\n",
    file: TextIO | None = None,
    flush: bool = False,
) -> None:
    """print() that never fails on characters the console cannot encode."""
    configure_stdout()
    print(*args, sep=sep, end=end, file=file, flush=flush)
