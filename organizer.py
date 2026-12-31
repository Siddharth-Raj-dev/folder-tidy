"""Sorting logic for Folder Tidy. No user interface code lives here."""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

CATEGORIES = {
    "Images": "jpg jpeg png gif bmp webp svg heic heif tif tiff ico raw cr2 nef arw psd avif",
    "Videos": "mp4 mov avi mkv webm wmv flv m4v mpg mpeg 3gp",
    "Music": "mp3 wav flac aac ogg m4a wma aiff opus mid midi",
    "Documents": "pdf doc docx odt rtf txt md pages tex epub mobi",
    "Spreadsheets": "xls xlsx xlsm csv tsv ods numbers",
    "Presentations": "ppt pptx odp key",
    "Archives": "zip rar 7z tar gz tgz bz2 xz zst",
    "Installers": "exe msi dmg pkg deb rpm appimage apk iso",
    "Code": "py js ts jsx tsx html css json xml yaml yml java c cpp h cs go rs rb php sh bat ps1 sql ipynb",
    "Fonts": "ttf otf woff woff2",
}
OTHER = "Other"
_BY_EXTENSION = {ext: name for name, exts in CATEGORIES.items() for ext in exts.split()}

# Browsers use these while a download is still running.
_UNFINISHED = {".crdownload", ".part", ".partial", ".download", ".opdownload", ".tmp"}
_SYSTEM_FILES = {"desktop.ini", "thumbs.db"}


@dataclass(frozen=True)
class Move:
    source: Path
    target: Path


@dataclass
class Result:
    moved: int
    problems: list[str]


def data_dir() -> Path:
    """Where undo records are kept."""
    return Path(os.environ.get("FOLDER_TIDY_DATA") or Path.home() / ".folder-tidy")


def category_for(path: Path) -> str:
    return _BY_EXTENSION.get(path.suffix.lower().lstrip("."), OTHER)


def why_unsafe(folder: Path) -> str | None:
    """Explain why a folder must not be sorted, or return None if it is fine."""
    if not folder.is_dir():
        return "That folder does not exist."
    folder = folder.resolve()
    if folder == Path(folder.anchor):
        return "This is the top of a drive. Please choose a folder inside it."
    if folder == Path.home().resolve():
        return "This is your whole home folder. Please choose a folder inside it, such as Downloads."
    if sys.platform == "win32":
        names = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")
        system = [Path(os.environ[n]) for n in names if os.environ.get(n)]
    else:
        system = [Path(p).resolve() for p in (
            "/bin", "/sbin", "/lib", "/usr", "/etc", "/boot", "/dev", "/proc", "/sys",
            "/System", "/Library", "/Applications",
        )]
    if any(folder == s or s in folder.parents for s in system):
        return "This folder belongs to your computer's system, so sorting it could break things."
    if (folder / ".git").exists():
        return "This looks like a code project, so sorting it could break it."
    return None


def _is_sortable(path: Path) -> bool:
    return (
        not path.name.startswith(".")
        and not path.name.startswith("~$")  # Office lock files
        and path.name.lower() not in _SYSTEM_FILES
        and path.suffix.lower() not in _UNFINISHED
        and not path.is_symlink()
        and path.is_file()
    )


def _key(path: Path) -> str:
    # Windows and macOS treat "A.txt" and "a.txt" as the same file.
    return str(path).casefold()


def _free_name(wanted: Path, taken: set[str] = frozenset()) -> Path:
    """Return wanted, or "name (1).ext" and so on if that name is in use."""
    candidate, n = wanted, 0
    while os.path.lexists(candidate) or _key(candidate) in taken:
        n += 1
        candidate = wanted.with_name(f"{wanted.stem} ({n}){wanted.suffix}")
    return candidate


def plan(folder: Path, by: str = "type") -> list[Move]:
    """List the moves that would tidy folder. Changes nothing on disk.

    Only files directly inside the folder are included. Subfolders are left alone.
    """
    if by not in ("type", "date"):
        raise ValueError(f"unknown way to sort: {by}")
    moves: list[Move] = []
    taken: set[str] = set()
    for path in sorted(Path(folder).iterdir(), key=lambda p: p.name.casefold()):
        try:
            if not _is_sortable(path):
                continue
            if by == "type":
                group = category_for(path)
            else:
                group = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m")
        except OSError:
            continue  # disappeared or unreadable while we were looking
        directory = Path(folder) / group
        if os.path.lexists(directory) and not directory.is_dir():
            directory = Path(folder) / f"{group} (sorted)"
        target = _free_name(directory / path.name, taken)
        taken.add(_key(target))
        moves.append(Move(path, target))
    return moves


def apply(folder: Path, moves: list[Move]) -> Result:
    """Carry out moves. Never overwrites a file.

    Each move is recorded before it happens, so even an interrupted run can be undone.
    """
    if not moves:
        return Result(0, [])
    folder = Path(folder).resolve()
    records = data_dir()
    records.mkdir(parents=True, exist_ok=True)
    record = records / f"{time.time_ns()}.jsonl"
    moved, problems = 0, []
    with record.open("w", encoding="utf-8") as log:
        def write(entry: dict) -> None:
            log.write(json.dumps(entry) + "\n")
            log.flush()

        write({"folder": str(folder)})
        for move in moves:
            source, target = move.source.absolute(), move.target.absolute()
            logged = False
            try:
                if not os.path.lexists(source):
                    raise FileNotFoundError("it is no longer there")
                if not target.parent.exists():
                    target.parent.mkdir()
                    write({"created": str(target.parent)})
                target = _free_name(target)
                write({"from": str(source), "to": str(target)})
                logged = True
                shutil.move(source, target)
                moved += 1
            except OSError as error:
                if logged:
                    write({"failed": str(target)})
                problems.append(f"{source.name}: {error.strerror or error}")
    if not moved:
        record.unlink()
    return Result(moved, problems)


def _read_record(record: Path) -> tuple[str, list[str], list[tuple[str, str]]]:
    folder, created, moves = "", [], {}
    for line in record.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue  # last line cut short by a crash
        if "folder" in entry:
            folder = entry["folder"]
        elif "created" in entry:
            created.append(entry["created"])
        elif "failed" in entry:
            moves.pop(entry["failed"], None)
        elif "to" in entry:
            moves[entry["to"]] = entry["from"]
    return folder, created, [(source, target) for target, source in moves.items()]


def last_run(folder: Path) -> Path | None:
    """Find the newest undo record for folder."""
    wanted = str(Path(folder).resolve())
    for record in sorted(data_dir().glob("*.jsonl"), reverse=True):
        try:
            if _read_record(record)[0] == wanted:
                return record
        except OSError:
            continue
    return None


def undo_moves(folder: Path) -> list[Move]:
    """List what undo would put back, as the moves that were made."""
    record = last_run(folder)
    if record is None:
        return []
    return [Move(Path(source), Path(target)) for source, target in _read_record(record)[2]]


def undo(folder: Path) -> Result:
    """Put the files from the last tidy of folder back where they were."""
    record = last_run(folder)
    if record is None:
        return Result(0, ["There is nothing to undo for this folder."])
    folder_name, created, moves = _read_record(record)
    moved, problems, remaining = 0, [], []
    for source, target in reversed(moves):
        if not os.path.lexists(target):
            problems.append(f"{Path(target).name}: it was moved, renamed or deleted since")
            continue
        try:
            shutil.move(target, _free_name(Path(source)))
            moved += 1
        except OSError as error:
            problems.append(f"{Path(target).name}: {error.strerror or error}")
            remaining.append((source, target))
    for directory in created:
        try:
            os.rmdir(directory)  # only succeeds if the folder is empty
        except OSError:
            pass
    if remaining:  # keep these so that undo can be tried again
        lines = [{"folder": folder_name}, *({"created": c} for c in created)]
        lines += [{"from": s, "to": t} for s, t in reversed(remaining)]
        record.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    else:
        record.unlink()
    return Result(moved, problems)
