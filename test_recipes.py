import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from extract_recipes import classify, images, open_index, save_result, export, main


class RecipeTests(unittest.TestCase):
    def test_clear_recipe(self):
        self.assertEqual(classify("Pancakes\nIngredients\n1 cup flour\n2 eggs\n"
                                  "Mix and cook for 2 minutes", .95), "recipe")

    def test_recipe_without_heading(self):
        self.assertEqual(classify("1 cup butter\n2 cups sugar\n3 eggs\n"
                                  "Mix and bake for 20 minutes", .95), "recipe")

    def test_partial_recipe(self):
        self.assertEqual(classify("1 tsp cinnamon", .95), "review")

    def test_low_confidence(self):
        self.assertEqual(classify("Ingredients\n1 cup flour\n2 eggs", .5), "review")

    def test_unrelated(self):
        self.assertEqual(classify("Happy birthday! See you next week.", .9), "other_text")
        self.assertEqual(classify("", 0), "no_text")

    def test_scan_excludes_venv(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.JPG").touch()
            (root / "venv").mkdir()
            (root / "venv" / "b.png").touch()
            (root / "album").mkdir()
            (root / "album" / "c.png").touch()
            self.assertEqual({p.name for p in images(root, False)}, {"a.JPG"})
            self.assertEqual({p.name for p in images(root, True)}, {"a.JPG", "c.png"})

    def test_cache_and_preserve_edits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = open_index(root)
            save_result(db, "a.jpg", 1, 2, "recipe", "Ingredients", .9)
            self.assertEqual(db.execute("SELECT text FROM scans").fetchone()[0], "Ingredients")
            db.close()
            export(root, "a.jpg", 1, 2, "recipe", "Ingredients", .9, False)
            dest = next((root / "Recipes").glob("*.txt"))
            dest.write_text("My edits", encoding="utf-8")
            export(root, "a.jpg", 1, 2, "recipe", "New text", .9, False)
            self.assertEqual(dest.read_text(encoding="utf-8"), "My edits")

    def test_review_all(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            export(root, "a.jpg", 1, 2, "other_text", "Some text", .9, False)
            self.assertFalse((root / "Other Text").exists())
            export(root, "a.jpg", 1, 2, "other_text", "Some text", .9, True)
            self.assertEqual(len(list((root / "Other Text").glob("*.txt"))), 1)


    def test_progress_stop_and_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("a.jpg", "b.jpg", "c.jpg"):
                (root / name).touch()
            events = []
            def should_stop():
                return any(e.get("done") == 1 for e in events)
            with patch("extract_recipes.make_ocr") as factory:
                factory.return_value.return_value = ("Ingredients\n1 cup flour\n2 eggs", .95)
                self.assertEqual(main(["--source", temp], events.append, should_stop), 130)
                self.assertEqual(factory.return_value.call_count, 1)
                self.assertEqual(events[-1]["phase"], "stopped")
                events.clear()
                self.assertEqual(main(["--source", temp], events.append), 0)
                self.assertEqual(factory.return_value.call_count, 3)
                self.assertEqual(events[-1]["done"], 3)
                self.assertEqual(events[-1]["counts"]["cached"], 1)
                self.assertEqual(events[-1]["counts"]["recipe"], 3)


if __name__ == "__main__":
    unittest.main()
