"""Build the downloadable app for the computer this runs on.

    pip install pyinstaller pillow
    python build.py
"""

import sys

import PyInstaller.__main__

args = ["folder_tidy.py", "--name", "Folder Tidy", "--windowed", "--noconfirm", "--clean",
        "--icon", "assets/icon.png"]
for picture in ("rat.png", "rat@2x.png", "icon.png"):
    args += ["--add-data", f"assets/{picture}:assets"]
if sys.platform != "darwin":  # a Mac app is already a single item
    args.append("--onefile")
PyInstaller.__main__.run(args)
