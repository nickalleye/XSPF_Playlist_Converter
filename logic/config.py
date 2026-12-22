"""Application configuration loading.

Sources (in priority order):
  1. userdata/config.toml (local, not committed);
  2. defaults from this module (used when the file is missing).

The userdata folder and config.toml are created automatically on demand,
so nothing is hardcoded in the code.

Paths in config.toml may be relative — they are resolved against the project root.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
USERDATA_DIR = PROJECT_ROOT / "userdata"
CONFIG_PATH = USERDATA_DIR / "config.toml"
CONFIG_EXAMPLE_PATH = PROJECT_ROOT / "config.example.toml"

PLAYLIST_SUFFIX = ".xspf"

# Defaults (match config.example.toml).
# Neutral paths for end users; personal paths go into userdata/config.toml.
DEFAULT_PROFILES: dict[str, dict] = {
    "android": {
        "codec": "android",
        "description": "Linux library (Strawberry) → Android (AIMP)",
        "map": [["/home/user/music/", "/storage/emulated/0/Music/"]],
        "substitutions": [],
        "file_prefix": True,
    },
    "linux": {
        "codec": "linux",
        "description": "Windows drives (M:) → Linux library (Strawberry)",
        "map": [["M:/", "/home/user/music/"]],
        "substitutions": [],
        "file_prefix": True,
    },
    "windows": {
        "codec": "windows",
        "description": "Linux library → Windows drives (AIMP)",
        "map": [["/home/user/music/", "M:/"]],
        "substitutions": [],
        "file_prefix": True,
    },
    "steamdeck": {
        "codec": "steamdeck",
        "description": "Linux library → Steam Deck SD card (Strawberry)",
        "map": [
            ["/home/user/music/", "/run/media/SDcard/music/"],
        ],
        "substitutions": [],
        "file_prefix": True,
    },
}

DEFAULT_PATHS: dict[str, str] = {
    "userdata": "userdata",
    "sync_source": "/home/user/music/",
    "sync_destination": "/run/media/SDcard/music/",
    "sync_log": "userdata/sync_music.log",
}


@dataclass(frozen=True)
class AppConfig:
    """Resolved configuration with absolute paths."""

    userdata: Path
    sync_source: Path
    sync_destination: Path
    sync_log: Path
    profiles: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def default(cls) -> AppConfig:
        return cls(
            userdata=_resolve(DEFAULT_PATHS["userdata"]),
            sync_source=_resolve(DEFAULT_PATHS["sync_source"]),
            sync_destination=_resolve(DEFAULT_PATHS["sync_destination"]),
            sync_log=_resolve(DEFAULT_PATHS["sync_log"]),
            profiles=dict(DEFAULT_PROFILES),
        )

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> AppConfig:
        """Read config.toml (if present) over the defaults."""
        data: dict = {}
        if path.exists():
            with path.open("rb") as fh:
                data = tomllib.load(fh)
        return cls._from_dict(data)

    @classmethod
    def _from_dict(cls, data: dict) -> AppConfig:
        base = cls.default()
        paths = data.get("paths", {})
        profiles_data = data.get("profiles", {})

        profiles = {name: dict(spec) for name, spec in base.profiles.items()}
        for name, spec in profiles_data.items():
            if isinstance(spec, dict):
                profiles[name] = dict(spec)

        return cls(
            userdata=_resolve(paths.get("userdata", str(base.userdata))),
            sync_source=_resolve(paths.get("sync_source", str(base.sync_source))),
            sync_destination=_resolve(paths.get("sync_destination", str(base.sync_destination))),
            sync_log=_resolve(paths.get("sync_log", str(base.sync_log))),
            profiles=profiles,
        )


def _resolve(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def ensure_userdata_dir() -> Path:
    """Create the userdata folder (and an empty config.toml) if missing."""
    USERDATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(
            "# XSPF Playlist Converter configuration.\n"
            "# Copy settings from config.example.toml here.\n"
            "# If this file is empty, the defaults are used.\n",
            encoding="utf-8",
        )
    return USERDATA_DIR


def load_config() -> AppConfig:
    """Application configuration (userdata/config.toml if it exists)."""
    return AppConfig.load()


def save_sync_paths(
    source: Path,
    destination: Path,
    log_file: Path | None = None,
    path: Path = CONFIG_PATH,
) -> None:
    """Save sync paths into [paths] without touching other sections."""
    data: dict = {}
    if path.exists():
        with path.open("rb") as fh:
            try:
                data = tomllib.load(fh)
            except tomllib.TOMLDecodeError:
                data = {}

    paths = dict(data.get("paths", {}))
    paths["sync_source"] = str(source)
    paths["sync_destination"] = str(destination)
    if log_file is not None:
        paths["sync_log"] = str(log_file)
    data["paths"] = paths

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_dump_toml(data), encoding="utf-8")


def _dump_toml(data: dict) -> str:
    """Minimal TOML serializer (no external dependencies)."""
    lines: list[str] = []

    scalars = {k: v for k, v in data.items() if not isinstance(v, dict)}
    tables = {k: v for k, v in data.items() if isinstance(v, dict)}

    if scalars:
        lines.extend(_dump_scalars(scalars))
        lines.append("")

    for name, table in tables.items():
        lines.append(f"[{_toml_key(name)}]")
        if isinstance(table, dict) and any(isinstance(v, dict) for v in table.values()):
            lines.extend(_dump_scalars({k: v for k, v in table.items() if not isinstance(v, dict)}))
            for subname, subt in table.items():
                if isinstance(subt, dict):
                    lines.append("")
                    lines.append(f"[{_toml_key(name)}.{_toml_key(subname)}]")
                    lines.extend(_dump_scalars(subt))
        else:
            lines.extend(_dump_scalars(table))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _dump_scalars(d: dict) -> list[str]:
    return [f"{_toml_key(k)} = {_toml_value(v)}" for k, v in d.items()]


def _toml_key(k: str) -> str:
    if k and all(c.isalnum() or c in "-_" for c in k):
        return k
    return _toml_string(k)


def _toml_value(v: object) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return _toml_string(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        inner = ", ".join(f"{_toml_key(k)} = {_toml_value(x)}" for k, x in v.items())
        return "{ " + inner + " }" if inner else "{}"
    return _toml_string(str(v))


def _toml_string(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
