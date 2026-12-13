import random
import unittest

from app.generators import english


class EnglishTest(unittest.TestCase):
    def test_generate_items_structure(self):
        rng = random.Random(11)
        for level in english.LEVELS:
            for _ in range(50):
                items = english.generate_items(rng, level, 6)
                self.assertEqual(len(items), 6)
                self.assertEqual(items[-2][0]["type"], "read")
                self.assertEqual(items[-1][0]["type"], "write")
                for prompt, answer in items[:-2]:
                    self.assertIn(answer["value"], prompt["options"])

    def test_words_have_emoji(self):
        for word, emoji in english.WORDS:
            self.assertTrue(word.islower())
            self.assertTrue(emoji)

    def test_options_are_unique(self):
        rng = random.Random(2)
        for _ in range(100):
            prompt, _ = english._picture_word(rng)
            self.assertEqual(len(prompt["options"]), len(set(prompt["options"])))

    def test_deterministic_with_seed(self):
        first = english.generate_items(random.Random("x"), 1, 6)
        second = english.generate_items(random.Random("x"), 1, 6)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
