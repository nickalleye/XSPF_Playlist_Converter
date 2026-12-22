"""Application working folders and profile selection (from config.toml)."""

from __future__ import annotations

from pathlib import Path

from .config import PLAYLIST_SUFFIX, AppConfig, load_config
from .profiles import ProfileRegistry


def userdata_dir() -> Path:
    """Playlist folder (from config.toml)."""
    return load_config().userdata


def list_playlists(directory: Path | None = None) -> list[Path]:
    """All XSPF playlists in the folder (sorted, excluding already converted ones)."""
    directory = directory or userdata_dir()
    if not directory.exists():
        return []
    return sorted(
        p for p in directory.iterdir()
        if p.is_file()
        and p.suffix.lower() == PLAYLIST_SUFFIX
        and not is_generated(p)
    )


def is_generated(path: Path) -> bool:
    """Generated file: name ends with _<profile>.xspf (or starts with sd_)."""
    stem = path.stem
    if stem.startswith("sd_"):
        return True
    return any(stem.endswith(f"_{name}") for name in registry().names())


def output_name(in_path: Path, profile_name: str) -> str:
    """Result name: input file stem + profile suffix."""
    return f"{in_path.stem}_{profile_name}{PLAYLIST_SUFFIX}"


def default_output_path(in_path: Path, profile_name: str, directory: Path | None = None) -> Path:
    directory = directory or userdata_dir()
    return directory / output_name(in_path, profile_name)


def registry(config: AppConfig | None = None) -> ProfileRegistry:
    if config is None:
        config = load_config()
    return ProfileRegistry.from_config(config)
