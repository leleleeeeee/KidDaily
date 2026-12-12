import random
import unittest

from app.generators import literacy


class LiteracyTest(unittest.TestCase):
    def test_bank_is_large_and_unique(self):
        self.assertGreaterEqual(len(literacy.CHAR_BANK), 250)
        self.assertEqual(len(literacy.CHAR_BANK), len(set(literacy.CHAR_BANK)))

    def test_generate_items(self):
        rng = random.Random(7)
        for _ in range(200):
            items = literacy.generate_items(rng, literacy.PER_PAGE)
            self.assertEqual(len(items), literacy.PER_PAGE)
            chars = [prompt["char"] for prompt, _ in items]
            self.assertEqual(len(chars), len(set(chars)))
            for prompt, answer in items:
                self.assertEqual(prompt["char"], answer["value"])

    def test_deterministic_with_seed(self):
        first = literacy.generate_items(random.Random("seed"))
        second = literacy.generate_items(random.Random("seed"))
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
