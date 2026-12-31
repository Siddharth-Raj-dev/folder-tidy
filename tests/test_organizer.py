import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import organizer
import rat


class OrganizerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.folder = base / "messy"
        self.folder.mkdir()
        patch = mock.patch.dict(os.environ, {"FOLDER_TIDY_DATA": str(base / "data")})
        patch.start()
        self.addCleanup(patch.stop)

    def add(self, name, text="x"):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return path

    def files(self):
        return {
            p.relative_to(self.folder).as_posix(): p.read_text()
            for p in self.folder.rglob("*") if p.is_file()
        }

    def tidy(self, by="type"):
        return organizer.apply(self.folder, organizer.plan(self.folder, by))

    def test_sorts_by_type_and_ignores_case(self):
        for name in ("a.JPG", "b.pdf", "c.unknown", "noextension"):
            self.add(name)
        self.assertEqual(self.tidy().moved, 4)
        self.assertEqual(
            set(self.files()),
            {"Images/a.JPG", "Documents/b.pdf", "Other/c.unknown", "Other/noextension"},
        )

    def test_sorts_by_month(self):
        path = self.add("a.txt")
        os.utime(path, (1718452800, 1718452800))  # 15 June 2024
        self.tidy("date")
        self.assertEqual(set(self.files()), {"2024-06/a.txt"})

    def test_plan_changes_nothing(self):
        self.add("a.txt")
        organizer.plan(self.folder)
        self.assertEqual(os.listdir(self.folder), ["a.txt"])

    def test_leaves_hidden_unfinished_and_nested_files(self):
        for name in (".hidden", "movie.mp4.crdownload", "desktop.ini", "~$a.docx", "sub/a.txt"):
            self.add(name)
        self.assertEqual(organizer.plan(self.folder), [])

    def test_never_overwrites(self):
        self.add("Documents/a.txt", "old")
        self.add("a.txt", "new")
        self.tidy()
        self.assertEqual(self.files(), {"Documents/a.txt": "old", "Documents/a (1).txt": "new"})

    def test_does_not_overwrite_file_that_appears_after_preview(self):
        self.add("a.txt", "new")
        moves = organizer.plan(self.folder)
        self.add("Documents/a.txt", "late")
        organizer.apply(self.folder, moves)
        self.assertEqual(self.files(), {"Documents/a.txt": "late", "Documents/a (1).txt": "new"})

    def test_file_with_the_same_name_as_a_category(self):
        self.add("Images", "a file")
        self.add("a.png", "picture")
        self.tidy()
        self.assertEqual(self.files(), {"Other/Images": "a file", "Images (sorted)/a.png": "picture"})

    def test_undo_restores_everything(self):
        self.add("a.txt", "1")
        self.add("b.png", "2")
        self.add("Images/b.png", "3")
        before = self.files()
        self.tidy()
        self.assertNotEqual(self.files(), before)
        self.assertEqual(organizer.undo(self.folder).problems, [])
        self.assertEqual(self.files(), before)
        self.assertFalse((self.folder / "Documents").exists())
        self.assertIsNone(organizer.last_run(self.folder))

    def test_undo_keeps_a_new_file_with_the_old_name(self):
        self.add("a.txt", "first")
        self.tidy()
        self.add("a.txt", "second")
        organizer.undo(self.folder)
        self.assertEqual(self.files(), {"a.txt": "second", "a (1).txt": "first"})

    def test_undo_reports_missing_files(self):
        self.add("a.txt")
        self.add("b.txt")
        self.tidy()
        (self.folder / "Documents/a.txt").unlink()
        result = organizer.undo(self.folder)
        self.assertEqual((result.moved, len(result.problems)), (1, 1))

    def test_undo_steps_back_through_runs(self):
        self.add("a.txt")
        self.tidy()
        self.add("b.txt")
        self.tidy()
        organizer.undo(self.folder)
        self.assertEqual(set(self.files()), {"Documents/a.txt", "b.txt"})
        organizer.undo(self.folder)
        self.assertEqual(set(self.files()), {"a.txt", "b.txt"})

    @staticmethod
    def crash():
        raise KeyboardInterrupt

    def test_undo_after_a_crash_partway(self):
        for name in ("a.txt", "b.txt"):
            self.add(name)

        real_move = organizer.shutil.move
        with mock.patch.object(organizer.shutil, "move") as fake:
            fake.side_effect = lambda a, b: real_move(a, b) if fake.call_count == 1 else self.crash()
            with self.assertRaises(KeyboardInterrupt):
                organizer.apply(self.folder, organizer.plan(self.folder))
        self.assertEqual(set(self.files()), {"Documents/a.txt", "b.txt"})
        organizer.undo(self.folder)
        self.assertEqual(set(self.files()), {"a.txt", "b.txt"})

    def test_missing_file_does_not_stop_the_rest(self):
        gone = self.add("a.txt")
        self.add("b.txt")
        moves = organizer.plan(self.folder)
        gone.unlink()
        result = organizer.apply(self.folder, moves)
        self.assertEqual((result.moved, len(result.problems)), (1, 1))

    def test_refuses_risky_folders(self):
        self.assertIsNone(organizer.why_unsafe(self.folder))
        self.assertTrue(organizer.why_unsafe(Path.home()))
        self.assertTrue(organizer.why_unsafe(Path(self.folder.anchor)))
        self.assertTrue(organizer.why_unsafe(self.folder / "missing"))
        (self.folder / ".git").mkdir()
        self.assertTrue(organizer.why_unsafe(self.folder))

    def test_rat_trips_account_for_every_file(self):
        for names, slots in ((["a.txt"], 1), ([f"{i}.txt" for i in range(50)] + ["a.png"], 2),
                             ([f"a.{e}" for e in "jpg mp4 mp3 pdf xls ppt zip exe py ttf zzz".split()], 8)):
            moves = [organizer.Move(p, self.folder / organizer.category_for(p) / p.name)
                     for p in map(Path, names)]
            shelves, trips = rat.plan_trips(moves)
            self.assertEqual(len(shelves), slots)
            self.assertEqual({t.slot for t in trips}, set(range(slots)))
            self.assertLessEqual(len(trips), rat.MAX_TRIPS)
            self.assertEqual(sum(t.files for t in trips), len(names))
        self.assertEqual(rat.plan_trips([]), ([], []))


if __name__ == "__main__":
    unittest.main()
