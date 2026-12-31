# Folder Tidy

Sort a messy folder in one click, with help from a rat in a janitor's uniform.

![A janitor rat carries files from a pile into a labelled cupboard](assets/rat.gif)

Point Folder Tidy at a folder such as Downloads. It shows where every file would go, and nothing moves until you press **Tidy up**. If you change your mind, press **Undo last tidy**.

## Download

Get the file for your computer from the [latest release](../../releases/latest):

| Computer | File |
| --- | --- |
| Windows | `Folder-Tidy-Windows.zip` |
| Mac with Apple silicon (M1 or later) | `Folder-Tidy-Mac-Apple-Silicon.zip` |
| Mac with Intel | `Folder-Tidy-Mac-Intel.zip` |
| Linux | `Folder-Tidy-Linux.tar.gz` |

The app is not signed with a paid developer certificate, so your computer will warn you the first time you open it:

- **Windows:** right-click the zip and choose **Extract All**, then open **Folder Tidy**. If you see a warning, choose **More info**, then **Run anyway**.
- **Mac:** try to open the app once, then go to **System Settings > Privacy & Security** and choose **Open Anyway**.

## What it does

- Sorts by type of file (Images, Documents, Music and so on) or by the month a file was last changed.
- Never overwrites a file. If a name is taken, the new file becomes `name (1).ext`.
- Leaves subfolders, hidden files and unfinished downloads alone.
- Refuses to sort system folders, your whole home folder, or code projects.
- Works offline and sends nothing anywhere. Undo records are kept in `.folder-tidy` in your home folder.

![The Folder Tidy window](assets/screenshot.png)

Click the rat to skip the animation, or untick **Animate the rat** to turn it off. For a big folder, each trip the rat makes stands for several files.

## Rules of use

The app shows these the first time you open it, and you must agree before you can use it. You can read them again with the **Rules of use** button.

- Only sort files that belong to you or that you have permission to manage.
- Do not use it on a work, school or shared computer unless the owner allows it.
- Check the preview before you tidy, and keep a backup of important files.
- You are responsible for how you use this app. It comes with no warranty.

## Run from source

You need Python 3.10 or later with Tk. There is nothing else to install.

```
python folder_tidy.py
```

Run the tests with `python -m unittest discover -s tests`. To build the app, run `pip install pyinstaller pillow`, then `python build.py`.

To change which file types go where, edit `CATEGORIES` in `organizer.py`.

## Publish a release

Create a release on GitHub with a new version tag, or push a tag yourself. GitHub builds all four downloads and adds them to the release:

```
git tag v1.1.0
git push origin v1.1.0
```

## License

[MIT](LICENSE)

## 🧀 Buy the rat some cheese

Folder Tidy is free. If the janitor rat cleaned up your mess, you can pay him in cheese!

### [🧀 Buy the rat some cheese](https://github.com/sponsors/Siddharth-Raj-dev)
