"""Parsing and building paths in XSPF <location>."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass

from .console import safe_print
from .profiles import Profile, detect_kind

_FILE_PREFIX = "file://"
_WINDOWS_PATH_RE = re.compile(r"^[A-Za-z]:/")
_MULTI_SLASH_RE = re.compile(r"/{2,}")

# characters quote() leaves alone but which are meaningful in a URI
# (path separator and drive separator)
_URI_SAFE = "/:"


@dataclass(frozen=True)
class ParsedLocation:
    """A parsed <location> string."""

    raw_path: str          # decoded path without file://
    had_file_prefix: bool
    kind: str | None


def parse_location(location: str) -> ParsedLocation:
    """Decode a <location> into a bare path and detect its kind."""
    had_prefix = location.startswith(_FILE_PREFIX)
    path = location[len(_FILE_PREFIX):] if had_prefix else location

    path = urllib.parse.unquote(path)

    # file://localhost/M:/... — strip the host
    if path.startswith("localhost/"):
        path = path[len("localhost/"):]
        if not path.startswith("/"):
            path = "/" + path

    path = path.replace("\\", "/")
    return ParsedLocation(path, had_prefix, detect_kind(path))


def build_uri(path: str, *, file_prefix: bool) -> str:
    """Build a <location> from a bare path.

    XSPF <location> is an anyURI, so spaces and non-ASCII characters
    must be percent-encoded (AIMP parses location as a URI).
    """
    path = _MULTI_SLASH_RE.sub("/", path)
    if not path.startswith("/") and not _WINDOWS_PATH_RE.match(path):
        path = "/" + path
    quoted = urllib.parse.quote(path, safe=_URI_SAFE)
    if not file_prefix:
        return quoted
    # file:// + M:/... must yield file:///M:/..., and file:// + /mnt/... yields file:///mnt/...
    if _WINDOWS_PATH_RE.match(path):
        return "file:///" + quoted
    return "file://" + quoted


def convert_location(location: str, profile: Profile) -> str:
    """Convert a single <location> value for the selected profile."""
    parsed = parse_location(location)
    path = parsed.raw_path
    matched = False

    if parsed.kind != profile.target_kind:
        mapped, matched = profile.map_path(path)
        if not matched:
            safe_print(f"[WARN] No mapping found for: {path}")
        path = mapped

    path = profile.apply_substitutions(path)
    return build_uri(path, file_prefix=profile.file_prefix)
