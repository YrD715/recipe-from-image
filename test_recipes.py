import tempfile
import unittest
from pathlib import Path
from extract_recipes import classify, images, open_index, save_result, export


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


if __name__ == "__main__":
    unittest.main()
