"""Music library sync (desktop -> Steam Deck SD card).

A thin wrapper around rsync: copies/deletes/updates files while keeping the
folder structure, and returns a parsed summary.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SyncResult:
    """Summary of a single rsync run."""

    copied: int = 0
    removed: int = 0
    updated: int = 0
    return_code: int = 0
    output: str = ""


@dataclass(frozen=True)
class SyncConfig:
    """Where to sync from and to."""

    source: Path
    destination: Path
    log_file: Path | None = None


def rsync_available() -> bool:
    return shutil.which("rsync") is not None


def parse_rsync_output(output: str) -> SyncResult:
    """Count copied/deleted/updated files from rsync itemized output.

    A line like ">f+++++++++ file" is a new file;
    a line like ">f.st....... file" is an updated file (size changed).
    """
    copied = 0
    updated = 0
    removed = 0
    for line in output.splitlines():
        if line.startswith("*deleting"):
            removed += 1
        elif line.startswith(">f"):
            flags = line[len(">f"):].split(" ", 1)[0]
            if "+" in flags:
                copied += 1
            elif "s" in flags:
                updated += 1
    return SyncResult(copied=copied, removed=removed, updated=updated, output=output)


def sync_music(config: SyncConfig, *, run_id: str = "") -> SyncResult:
    """Run rsync --delete and return a parsed summary."""
    if not rsync_available():
        raise RuntimeError("rsync is not installed")

    # trailing slash on the source = sync the folder CONTENTS
    source = str(config.source).rstrip("/") + "/"
    destination = str(config.destination)

    cmd = [
        "rsync",
        "-avh",
        "--delete",
        "--itemize-changes",
        source,
        destination,
    ]

    completed = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    output = completed.stdout + completed.stderr
    result = parse_rsync_output(output)
    result = SyncResult(
        copied=result.copied,
        removed=result.removed,
        updated=result.updated,
        return_code=completed.returncode,
        output=output,
    )

    if config.log_file is not None:
        _append_log(config, result, run_id)

    return result


def _append_log(config: SyncConfig, result: SyncResult, run_id: str) -> None:
    log_file = config.log_file
    if log_file is None:
        return
    header = f"===== sync {run_id} =====\n"
    summary = (
        f"Source: {config.source}\n"
        f"Destination: {config.destination}\n"
        f"Copied/Added: {result.copied}\n"
        f"Removed: {result.removed}\n"
        f"Updated: {result.updated}\n"
        f"Rsync return code: {result.return_code}\n"
    )
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(header + result.output + "\n" + summary + "\n")
