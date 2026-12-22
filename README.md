# XSPF Playlist Converter

Converts XSPF playlists between platforms (Linux / Windows / Android / Steam Deck)
and syncs a music library to a Steam Deck SD card (via `rsync`).

Includes a small tkinter GUI with two tabs: "Convert" and "Sync".

## Structure

```
.
├── gui.py                  # GUI (tkinter)
├── config.example.toml     # example config — copy to userdata/config.toml
├── logic/                  # all logic, no GUI dependency
│   ├── config.py           # config.toml loading + defaults
│   ├── profiles.py         # profiles (path mapping) and platform detection
│   ├── paths.py            # parsing/building file:// URIs
│   ├── xspf.py             # XSPF conversion
│   ├── settings.py         # userdata folder, playlist list, profiles
│   ├── sync.py             # rsync wrapper
│   └── convert_xspf*.py    # CLI wrappers for each profile
└── userdata/               # local data: .xspf and config.toml (not in git)
```

## Installation and running

Requires Python 3.11+ (`tomllib` from the standard library is used) and
`rsync` for sync.

```bash
# 1. (optional) personal config with your paths
mkdir -p userdata
cp config.example.toml userdata/config.toml
# edit the paths — config.toml is not tracked by git

# 2. GUI
python3 gui.py
```

If `userdata/config.toml` is missing, the defaults from `logic/config.py` are used.
The `userdata/` folder and an empty `config.toml` are created automatically at startup.

## Configuration

`userdata/config.toml` (see `config.example.toml`):

- `[paths]` — `userdata`, `sync_source`, `sync_destination`, `sync_log`.
  Relative paths are resolved against the project root; `~` is supported.
- `[profiles.<name>]` — `codec` (android / linux / windows / steamdeck),
  `description`, `map` (`[from, to]` pairs), `substitutions` (point
  replacements after mapping), `file_prefix`.

After a successful sync, the GUI saves the chosen sync paths back into
`userdata/config.toml`, so they are remembered on the next launch.

## CLI

```bash
python3 logic/convert_xspf_and.py <input.xspf> [output.xspf]   # Linux → Android
python3 logic/convert_xspf_win.py <input.xspf> [output.xspf]   # Linux → Windows
python3 logic/convert_xspf_sd.py  <input.xspf> [output.xspf]   # Linux → Steam Deck
python3 logic/convert_xspf.py     <input.xspf> [output.xspf]   # Windows → Linux
```

Also available as modules: `python3 -m logic.convert_xspf_and <input.xspf> [output.xspf]`.

## Notes

- Relative paths in playlists are not converted: AIMP on Android breaks on
  them (album art icons disappear), so such paths are left as-is with a
  warning in the log.
- Re-running is idempotent; already converted files (`*_<profile>.xspf`) are
  excluded from the original playlist list.
