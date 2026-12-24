#!/usr/bin/env python3
"""Simple GUI for XSPF playlist conversion and music sync.

Run: python3 gui.py
"""

from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from logic.config import ensure_userdata_dir, load_config, save_sync_paths
from logic.settings import (
    PLAYLIST_SUFFIX,
    default_output_path,
    list_playlists,
    registry,
    userdata_dir,
)
from logic.sync import SyncConfig, SyncResult, rsync_available, sync_music
from logic.xspf import convert_xspf_file


class ConvertTab(ttk.Frame):
    """XSPF playlist conversion tab."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, padding=10)

        self._registry = registry()
        self._profile_names = list(self._registry.names())

        self._in_path = tk.StringVar(value="")
        self._profile_name = tk.StringVar(value=self._profile_names[0])
        self._status = tk.StringVar(value="")

        self._build_ui()
        self._refresh_playlists()
        self._refresh_output()

    def _build_ui(self) -> None:
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text="Playlist from userdata:").grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))
        self._listbox = tk.Listbox(self, height=8, exportselection=False)
        self._listbox.grid(row=1, column=0, columnspan=2, sticky=tk.NSEW, pady=(0, 8))
        self._listbox.bind("<<ListboxSelect>>", self._on_select_playlist)
        self.rowconfigure(1, weight=1)

        buttons_row = ttk.Frame(self)
        buttons_row.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        ttk.Button(buttons_row, text="Refresh list", command=self._refresh_playlists).pack(side=tk.LEFT)
        ttk.Button(buttons_row, text="Choose file…", command=self._browse_input).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(self, text="Input file:").grid(row=3, column=0, columnspan=2, sticky=tk.W)
        ttk.Entry(self, textvariable=self._in_path).grid(row=4, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))

        ttk.Label(self, text="Profile:").grid(row=5, column=0, sticky=tk.W)
        profile_box = ttk.Combobox(
            self,
            textvariable=self._profile_name,
            state="readonly",
            values=[self._registry.get(n).description for n in self._profile_names],
        )
        profile_box.grid(row=5, column=1, sticky=tk.EW, pady=(0, 8))
        self._profile_box = profile_box
        self._profile_box.current(0)
        self._profile_box.bind("<<ComboboxSelected>>", self._on_profile_change)

        ttk.Label(self, text="Save to:").grid(row=6, column=0, columnspan=2, sticky=tk.W)
        out_row = ttk.Frame(self)
        out_row.grid(row=7, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        self._out_path = tk.StringVar(value="")
        ttk.Entry(out_row, textvariable=self._out_path).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(out_row, text="…", width=3, command=self._browse_output).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Button(self, text="Convert", command=self._convert).grid(
            row=8, column=0, columnspan=2, sticky=tk.EW, pady=(4, 6)
        )

        ttk.Label(self, textvariable=self._status, foreground="gray").grid(
            row=9, column=0, columnspan=2, sticky=tk.W
        )

    # ---- events ----

    def _refresh_playlists(self) -> None:
        self._listbox.delete(0, tk.END)
        self._playlists = list_playlists()
        for p in self._playlists:
            self._listbox.insert(tk.END, p.name)

    def _selected_playlist(self) -> Path | None:
        selection = self._listbox.curselection()
        if not selection:
            return None
        return self._playlists[selection[0]]

    def _on_select_playlist(self, _event: object = None) -> None:
        p = self._selected_playlist()
        if p is not None:
            self._in_path.set(str(p))
            self._refresh_output()

    def _on_profile_change(self, _event: object = None) -> None:
        self._refresh_output()

    def _profile(self):
        idx = self._profile_box.current()
        return self._registry.get(self._profile_names[idx])

    def _refresh_output(self) -> None:
        in_value = self._in_path.get().strip()
        if not in_value:
            return
        self._out_path.set(str(default_output_path(Path(in_value), self._profile().name)))

    def _browse_input(self) -> None:
        initial = userdata_dir()
        initial = initial if initial.exists() else Path.cwd()
        path = filedialog.askopenfilename(
            title="Choose an XSPF playlist",
            initialdir=str(initial),
            filetypes=[("XSPF", f"*{PLAYLIST_SUFFIX}"), ("All files", "*.*")],
        )
        if path:
            self._in_path.set(path)
            self._refresh_output()

    def _browse_output(self) -> None:
        current = Path(self._out_path.get() or (userdata_dir() / "output.xspf"))
        path = filedialog.asksaveasfilename(
            title="Where to save",
            initialdir=str(current.parent),
            initialfile=current.name,
            defaultextension=PLAYLIST_SUFFIX,
            filetypes=[("XSPF", f"*{PLAYLIST_SUFFIX}"), ("All files", "*.*")],
        )
        if path:
            self._out_path.set(path)

    def _convert(self) -> None:
        in_value = self._in_path.get().strip()
        out_value = self._out_path.get().strip()
        if not in_value:
            messagebox.showwarning("No file", "Choose an input XSPF playlist.")
            return
        in_path = Path(in_value)
        if not in_path.exists():
            messagebox.showerror("File not found", f"File not found:\n{in_path}")
            return
        if not out_value:
            out_value = str(default_output_path(in_path, self._profile().name))
            self._out_path.set(out_value)

        try:
            convert_xspf_file(in_path, Path(out_value), self._profile())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Error", f"Conversion failed:\n{exc}")
            self._status.set("Error: " + str(exc))
            return

        self._status.set(f"Done: {out_value}")
        messagebox.showinfo("Done", f"Playlist saved:\n{out_value}")


class SyncTab(ttk.Frame):
    """Music library sync tab (rsync)."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, padding=10)

        config = load_config()
        self._source = tk.StringVar(value=str(config.sync_source))
        self._dest = tk.StringVar(value=str(config.sync_destination))
        self._log_file = tk.StringVar(value=str(config.sync_log))
        self._status = tk.StringVar(value="")

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text="Source folder (desktop):").grid(row=0, column=0, columnspan=2, sticky=tk.W)
        src_row = ttk.Frame(self)
        src_row.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        ttk.Entry(src_row, textvariable=self._source).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(src_row, text="…", width=3, command=lambda: self._browse(self._source)).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(self, text="Target folder on SD card (Steam Deck):").grid(row=2, column=0, columnspan=2, sticky=tk.W)
        dst_row = ttk.Frame(self)
        dst_row.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        ttk.Entry(dst_row, textvariable=self._dest).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(dst_row, text="…", width=3, command=lambda: self._browse(self._dest)).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(self, text="Log file (optional):").grid(row=4, column=0, columnspan=2, sticky=tk.W)
        log_row = ttk.Frame(self)
        log_row.grid(row=5, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        ttk.Entry(log_row, textvariable=self._log_file).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(log_row, text="…", width=3, command=self._browse_log).pack(side=tk.LEFT, padx=(6, 0))

        self._sync_button = ttk.Button(self, text="Sync", command=self._sync)
        self._sync_button.grid(row=6, column=0, columnspan=2, sticky=tk.EW, pady=(4, 6))

        ttk.Label(self, textvariable=self._status, foreground="gray").grid(
            row=7, column=0, columnspan=2, sticky=tk.W
        )
        self._output = tk.Text(self, height=10, state=tk.DISABLED)
        self._output.grid(row=8, column=0, columnspan=2, sticky=tk.NSEW, pady=(8, 0))
        self.rowconfigure(8, weight=1)

        if not rsync_available():
            self._sync_button.configure(state=tk.DISABLED)
            self._status.set("rsync not found — sync unavailable.")

    def _browse(self, var: tk.StringVar) -> None:
        path = filedialog.askdirectory(title="Choose a folder", initialdir=str(Path.home()))
        if path:
            var.set(path)

    def _browse_log(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Where to write the log",
            initialdir=str(Path.home()),
            initialfile="sync_music.log",
        )
        if path:
            self._log_file.set(path)

    def _sync(self) -> None:
        source = self._source.get().strip()
        dest = self._dest.get().strip()
        if not source or not dest:
            messagebox.showwarning("No folders", "Specify the source folder and the SD card folder.")
            return
        source_path = Path(source)
        dest_path = Path(dest)
        if not source_path.exists():
            messagebox.showerror("No folder", f"Source folder not found:\n{source_path}")
            return
        if not dest_path.exists():
            messagebox.showerror("No folder", f"Target folder not found:\n{dest_path}")
            return
        if source_path.resolve() == dest_path.resolve():
            messagebox.showwarning("Same folder", "Source and destination are the same.")
            return

        log_value = self._log_file.get().strip()
        config = SyncConfig(
            source=source_path,
            destination=dest_path,
            log_file=Path(log_value) if log_value else None,
        )

        self._status.set("Syncing...")
        self._sync_button.configure(state=tk.DISABLED)
        self._clear_output()

        lines: queue.Queue[str | None] = queue.Queue()
        result_holder: dict[str, object] = {}

        def worker() -> None:
            try:
                result_holder["result"] = sync_music(config, on_output=lines.put)
            except Exception as exc:  # noqa: BLE001
                result_holder["error"] = exc
            finally:
                lines.put(None)

        worker_thread = threading.Thread(target=worker, daemon=True)
        worker_thread.start()

        def pump() -> None:
            while True:
                try:
                    item = lines.get_nowait()
                except queue.Empty:
                    break
                if item is None:
                    worker_thread.join()
                    self._finish_sync(result_holder, source_path, dest_path, log_value)
                    return
                self._append_output(item)
            self.after(50, pump)

        pump()

    def _finish_sync(
        self,
        result_holder: dict[str, object],
        source_path: Path,
        dest_path: Path,
        log_value: str,
    ) -> None:
        self._sync_button.configure(state=tk.NORMAL)

        error = result_holder.get("error")
        if error is not None:
            messagebox.showerror("Error", f"Sync failed:\n{error}")
            self._status.set("Error: " + str(error))
            return

        result = result_holder["result"]
        assert isinstance(result, SyncResult)
        summary = (
            f"Copied/added: {result.copied}\n"
            f"Removed: {result.removed}\n"
            f"Updated: {result.updated}\n"
            f"rsync exit code: {result.return_code}"
        )
        self._status.set(summary.replace("\n", ", "))
        self._append_output("\n" + summary + "\n")
        if result.return_code == 0:
            log_path = Path(log_value) if log_value else None
            try:
                save_sync_paths(source_path, dest_path, log_path)
            except OSError as exc:
                self._status.set(self._status.get() + f" | config not saved: {exc}")
            messagebox.showinfo("Done", summary)
        else:
            messagebox.showerror("rsync error", summary + f"\n\n{result.output}")

    def _clear_output(self) -> None:
        self._output.configure(state=tk.NORMAL)
        self._output.delete("1.0", tk.END)
        self._output.configure(state=tk.DISABLED)

    def _append_output(self, text: str) -> None:
        self._output.configure(state=tk.NORMAL)
        self._output.insert(tk.END, text)
        self._output.see(tk.END)
        self._output.configure(state=tk.DISABLED)


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("XSPF Playlist Converter")
        self.minsize(640, 480)

        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True)

        notebook.add(ConvertTab(notebook), text="Convert")
        notebook.add(SyncTab(notebook), text="Sync")


def main() -> None:
    ensure_userdata_dir()
    App().mainloop()


if __name__ == "__main__":
    main()
