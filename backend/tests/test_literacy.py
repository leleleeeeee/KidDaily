import random
import unittest

from app.generators import literacy


class LiteracyTest(unittest.TestCase):
    def test_bank_is_large_and_unique(self):
        self.assertGreaterEqual(len(literacy.CHAR_BANK), 250)
        self.assertEqual(len(literacy.CHAR_BANK), len(set(literacy.CHAR_BANK)))

    def test_words_cover_bank(self):
        self.assertEqual(set(literacy.WORDS), set(literacy.CHAR_BANK))
        for char, words in literacy.WORDS.items():
            self.assertGreaterEqual(len(words), 2)
            self.assertLessEqual(len(words), 3)
            self.assertEqual(len(words), len(set(words)))
            for word in words:
                self.assertIn(char, word)
                self.assertGreaterEqual(len(word), 2)

    def test_generate_items(self):
        rng = random.Random(7)
        for _ in range(200):
            items = literacy.generate_items(rng, literacy.PER_PAGE)
            self.assertEqual(len(items), literacy.PER_PAGE)
            chars = [prompt["char"] for prompt, _ in items]
            self.assertEqual(len(chars), len(set(chars)))
            for prompt, answer in items:
                self.assertEqual(prompt["char"], answer["value"])
                self.assertEqual(prompt["words"], literacy.WORDS[prompt["char"]])

    def test_deterministic_with_seed(self):
        first = literacy.generate_items(random.Random("seed"))
        second = literacy.generate_items(random.Random("seed"))
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
