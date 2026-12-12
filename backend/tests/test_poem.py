import random
import unittest

from app.generators import poem


class PoemTest(unittest.TestCase):
    def test_bank_size_and_shape(self):
        self.assertGreaterEqual(len(poem.POEMS), 50)
        keys = [(p["title"], p["author"]) for p in poem.POEMS]
        self.assertEqual(len(keys), len(set(keys)))
        for p in poem.POEMS:
            self.assertTrue(p["title"])
            self.assertTrue(p["author"])
            self.assertTrue(p["lines"])
            for line in p["lines"]:
                self.assertTrue(line)

    def test_generate_items(self):
        items = poem.generate_items(random.Random(1), 1)
        self.assertEqual(len(items), 1)
        prompt, answer = items[0]
        self.assertEqual(prompt["title"], answer["value"])
        self.assertTrue(prompt["lines"])


if __name__ == "__main__":
    unittest.main()
