"""Conversion profiles: which root path maps to which target.

Each profile describes one scenario: e.g. Linux Strawberry library to
Android AIMP library, or Windows drives to Linux.

Profile contents (source/target pairs, description) come from
config.toml (or the defaults in logic/config.py).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .config import AppConfig, load_config

# What the path looks like BEFORE conversion.
KIND_ANDROID = "android"   # /storage/emulated/0/...
KIND_LINUX = "linux"       # /home/user/music/...
KIND_WINDOWS = "windows"   # M:/main/...
KIND_STEAMDECK = "steamdeck" # /run/media/SDcard/...
KIND_RELATIVE = "relative" # ../../main/...

_WINDOWS_PATH_RE = re.compile(r"^/?[A-Za-z]:/")
_LINUX_PREFIXES = ("/mnt/", "/home/", "/media/", "/run/media/")
_RELATIVE_PREFIXES = ("../", "./")


def detect_kind(path: str) -> str | None:
    """Detect the platform from an already-decoded bare path."""
    if path.startswith("/storage/"):
        return KIND_ANDROID
    if path.startswith("/run/media/"):
        return KIND_STEAMDECK
    if path.startswith(_LINUX_PREFIXES):
        return KIND_LINUX
    if _WINDOWS_PATH_RE.match(path):
        return KIND_WINDOWS
    if path.startswith(_RELATIVE_PREFIXES):
        return KIND_RELATIVE
    return None


@dataclass(frozen=True)
class Profile:
    """A single path mapping rule."""

    name: str
    description: str

    # (source_root, target_root) pairs.
    path_map: Sequence[tuple[str, str]] = ()

    # Point replacements applied to the path after mapping.
    substitutions: Sequence[tuple[str, str]] = ()

    # Target path kind; paths of this kind are left untouched.
    target_kind: str = ""

    # Whether the result needs a file:// prefix (AIMP XSPF requires file:///).
    file_prefix: bool = True

    def map_path(self, path: str) -> tuple[str, bool]:
        """Apply the mapping. Returns (new path, matched)."""
        for src, dst in self.path_map:
            variants = (src, "/" + src) if not src.startswith("/") else (src,)
            for variant in variants:
                if path.startswith(variant):
                    return dst + path[len(variant):], True
        return path, False

    def apply_substitutions(self, path: str) -> str:
        for old, new in self.substitutions:
            path = path.replace(old, new)
        return path


def profile_from_config(name: str, spec: dict) -> Profile:
    """Build a Profile from the [profiles.<name>] config section."""
    raw_map = spec.get("map", [])
    path_map = tuple((str(src), str(dst)) for src, dst in raw_map)

    raw_subs = spec.get("substitutions", [])
    substitutions = tuple((str(old), str(new)) for old, new in raw_subs)

    return Profile(
        name=name,
        description=str(spec.get("description", name)),
        path_map=path_map,
        substitutions=substitutions,
        target_kind=str(spec.get("codec", name)),
        file_prefix=bool(spec.get("file_prefix", True)),
    )


@dataclass(frozen=True)
class ProfileRegistry:
    """A collection of profiles keyed by name."""

    profiles: dict[str, Profile] = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: AppConfig) -> ProfileRegistry:
        profiles = {
            name: profile_from_config(name, spec)
            for name, spec in config.profiles.items()
        }
        return cls(profiles=profiles)

    @classmethod
    def default(cls) -> ProfileRegistry:
        return cls.from_config(load_config())

    def get(self, name: str) -> Profile:
        return self.profiles[name]

    def names(self) -> Iterable[str]:
        return self.profiles.keys()
