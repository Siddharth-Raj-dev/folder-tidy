"""Folder Tidy: sort a messy folder, with a preview first and undo after."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from collections import defaultdict
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import organizer
from rat import ASSETS, Stage

__version__ = "1.1.0"

RULES = (
    "Only sort files that belong to you or that you have permission to manage.",
    "Do not use it on a work, school or shared computer unless the owner allows it.",
    "Check the preview before you tidy, and keep a backup of important files.",
    "You are responsible for how you use this app. It comes with no warranty.",
)


def count(n: int) -> str:
    return "1 file" if n == 1 else f"{n:,} files"


def readable_size(size: float) -> str:
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def screen_scale(root: tk.Tk) -> int:
    return 2 if root.winfo_fpixels("1i") >= 144 else 1  # 2 on high resolution screens


def agreement_file() -> Path:
    # Change the number if RULES changes in a way people need to agree to again.
    return organizer.data_dir() / "agreed-1"


class Notice(ttk.Frame):
    """Shown until the person agrees to RULES."""

    def __init__(self, root: tk.Tk, on_agree):
        super().__init__(root, padding=24)
        self.on_agree = on_agree
        self.agreed = tk.BooleanVar(value=False)
        scale = screen_scale(root)
        root.title("Folder Tidy")
        self.pack(fill="both", expand=True)
        ttk.Label(self, text="Before you start", font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
        for rule in RULES:
            ttk.Label(self, text=f"•  {rule}", wraplength=480 * scale).pack(anchor="w", pady=(12, 0))
        ttk.Checkbutton(
            self, text="I understand and agree", variable=self.agreed, command=self.update_button
        ).pack(anchor="w", pady=20)
        buttons = ttk.Frame(self)
        buttons.pack(fill="x")
        self.start_button = ttk.Button(buttons, text="Continue", command=self.agree)
        self.start_button.pack(side="right")
        ttk.Button(buttons, text="Quit", command=root.destroy).pack(side="right", padx=8)
        self.update_button()

    def update_button(self) -> None:
        self.start_button.state(["!disabled" if self.agreed.get() else "disabled"])

    def agree(self) -> None:
        try:
            agreement_file().parent.mkdir(parents=True, exist_ok=True)
            agreement_file().touch()
        except OSError:
            pass  # cannot be remembered, so it will be asked again next time
        self.destroy()
        self.on_agree()


class App(ttk.Frame):
    def __init__(self, root: tk.Tk):
        super().__init__(root, padding=16)
        self.root = root
        self.folder: Path | None = None
        self.moves: list[organizer.Move] = []
        self.folder_text = tk.StringVar(value="No folder chosen yet")
        self.status = tk.StringVar(value="Choose a folder to see how it would be sorted.")
        self.by = tk.StringVar(value="type")
        self.animate = tk.BooleanVar(value=True)
        self.busy = False

        root.title("Folder Tidy")
        root.iconphoto(True, tk.PhotoImage(master=root, file=ASSETS / "icon.png"))
        scale = screen_scale(root)
        root.geometry(f"{820 * scale}x{680 * scale}")
        root.minsize(720 * scale, 520 * scale)
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        self.choose_button = ttk.Button(top, text="Choose folder…", command=self.choose)
        self.choose_button.grid(row=0, column=0)
        ttk.Label(top, textvariable=self.folder_text).grid(row=0, column=1, sticky="w", padx=12)

        options = ttk.Frame(self)
        options.grid(row=1, sticky="ew", pady=12)
        ttk.Label(options, text="Sort by").pack(side="left")
        self.sort_buttons = []
        for text, value in (("Type of file", "type"), ("Month last changed", "date")):
            button = ttk.Radiobutton(
                options, text=text, value=value, variable=self.by, command=self.refresh
            )
            button.pack(side="left", padx=(12, 0))
            self.sort_buttons.append(button)
        ttk.Checkbutton(
            options, text="Animate the rat", variable=self.animate, command=self.toggle_animation
        ).pack(side="right")
        ttk.Button(options, text="Rules of use", command=self.show_rules).pack(side="right", padx=12)

        middle = ttk.Frame(self)
        middle.grid(row=2, sticky="nsew")
        middle.columnconfigure(0, weight=1)
        middle.rowconfigure(0, weight=1)
        ttk.Style().configure("Treeview", rowheight=26 * scale)
        self.tree = ttk.Treeview(middle, columns=("size",), selectmode="none")
        self.tree.heading("#0", text="New folder and files", anchor="w")
        self.tree.heading("size", text="Size", anchor="e")
        self.tree.column("size", width=100 * scale, stretch=False, anchor="e")
        self.tree.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(middle, command=self.tree.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=bar.set)

        self.stage = Stage(self, scale)
        self.stage.grid(row=3, sticky="ew", pady=(12, 0))

        bottom = ttk.Frame(self)
        bottom.grid(row=4, sticky="ew", pady=(12, 0))
        bottom.columnconfigure(0, weight=1)
        ttk.Label(bottom, textvariable=self.status, wraplength=440 * scale).grid(row=0, column=0, sticky="w")
        self.undo_button = ttk.Button(bottom, text="Undo last tidy", command=self.undo)
        self.undo_button.grid(row=0, column=1, padx=8)
        self.tidy_button = ttk.Button(bottom, text="Tidy up", command=self.tidy)
        self.tidy_button.grid(row=0, column=2)
        self.update_buttons()

    def show_rules(self) -> None:
        messagebox.showinfo("Rules of use", "\n\n".join(RULES))

    def choose(self) -> None:
        downloads = Path.home() / "Downloads"
        start = self.folder or (downloads if downloads.is_dir() else Path.home())
        chosen = filedialog.askdirectory(initialdir=start, title="Choose a folder to tidy")
        if chosen:
            self.open_folder(Path(chosen))

    def open_folder(self, folder: Path) -> None:
        reason = organizer.why_unsafe(folder)
        if reason:
            messagebox.showwarning("Please choose another folder", reason)
            return
        self.folder = folder
        self.folder_text.set(str(folder))
        self.refresh()

    def refresh(self, message: str = "") -> None:
        """Rebuild the preview from what is on disk now."""
        self.tree.delete(*self.tree.get_children())
        self.moves = []
        if self.folder is None:
            return
        try:
            self.moves = organizer.plan(self.folder, self.by.get())
        except OSError as error:
            message = f"This folder could not be read: {error.strerror or error}"
        groups = defaultdict(list)
        for move in self.moves:
            groups[move.target.parent.name].append(move)
        for name in sorted(groups):
            parent = self.tree.insert("", "end", text=f"{name}  ({count(len(groups[name]))})", open=True)
            for move in groups[name]:
                label = move.source.name
                if move.target.name != label:
                    label += f"  (will be named {move.target.name})"
                try:
                    size = readable_size(move.source.stat().st_size)
                except OSError:
                    size = ""
                self.tree.insert(parent, "end", text=label, values=(size,))
        if not message:
            message = (
                f"{count(len(self.moves))} to sort. Nothing moves until you press Tidy up."
                if self.moves else "This folder is already tidy."
            )
        self.stage.show(self.moves)
        self.status.set(message)
        self.update_buttons()

    def update_buttons(self) -> None:
        def enable(button, on):
            button.state(["!disabled" if on and not self.busy else "disabled"])

        enable(self.choose_button, True)
        for button in self.sort_buttons:
            enable(button, True)
        enable(self.tidy_button, self.moves)
        enable(self.undo_button, self.folder and organizer.last_run(self.folder))

    def toggle_animation(self) -> None:
        self.stage.lively = self.animate.get()
        if not self.stage.lively:
            self.stage.skip()

    def tidy(self) -> None:
        folder, moves = self.folder, self.moves
        self.run(lambda: organizer.apply(folder, moves), moves, False, "Sorting", "Sorted {}.")

    def undo(self) -> None:
        folder = self.folder
        self.run(lambda: organizer.undo(folder), organizer.undo_moves(folder), True,
                 "Putting back", "Put {} back.")

    def run(self, action, moves, reverse: bool, doing: str, done: str) -> None:
        """Move files in the background while the rat acts it out."""
        outcome = []

        def work():
            try:
                outcome.append(action())
            except Exception as error:  # shown to the user in finish
                outcome.append(error)

        self.busy = True
        self.update_buttons()
        self.status.set(f"{doing} {count(len(moves))}… Click the rat to skip the show.")
        # Not a daemon thread, so closing the window lets the move finish safely.
        threading.Thread(target=work).start()
        self.stage.play(moves, reverse, lambda: bool(outcome), lambda: self.finish(outcome[0], done))
        if not self.animate.get():
            self.stage.skip()

    def finish(self, result, message: str) -> None:
        self.busy = False
        if isinstance(result, Exception):
            self.refresh()
            messagebox.showerror("Something went wrong", str(result))
            return
        self.refresh(message.format(count(result.moved)))
        if result.problems:
            shown = "\n".join(result.problems[:10])
            extra = len(result.problems) - 10
            if extra > 0:
                shown += f"\n…and {extra} more"
            messagebox.showwarning("Some files need a look", shown)


def main() -> None:
    if "--version" in sys.argv:
        print(__version__)
        return
    if sys.platform == "win32":  # sharp text on high resolution screens
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    if sys.platform.startswith("linux"):
        ttk.Style().theme_use("clam")
    if "--smoke-test" in sys.argv:  # used by the build to check that the app starts
        App(root)
        root.after(500, root.destroy)
    elif agreement_file().exists():
        App(root)
    else:
        Notice(root, on_agree=lambda: App(root))
    root.mainloop()


if __name__ == "__main__":
    main()
