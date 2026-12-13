import random
import unittest

from app.generators import pinyin


class PinyinTest(unittest.TestCase):
    def test_generate_items_structure(self):
        rng = random.Random(3)
        for level in pinyin.LEVELS:
            for _ in range(50):
                items = pinyin.generate_items(rng, level, 6)
                self.assertEqual(len(items), 6)
                self.assertEqual(items[-2][0]["type"], "read")
                self.assertEqual(items[-1][0]["type"], "write")
                for prompt, answer in items[:-2]:
                    self.assertIn(answer["value"], prompt["options"])
                    self.assertEqual(len(prompt["options"]), len(set(prompt["options"])))

    def test_tone_answer_is_valid(self):
        rng = random.Random(5)
        for _ in range(100):
            _, answer = pinyin._tone_item(rng)
            self.assertIn(answer["value"], pinyin.TONE_NAMES)

    def test_blend_matches_initial_and_final(self):
        rng = random.Random(9)
        for _ in range(100):
            prompt, answer = pinyin._blend_item(rng)
            self.assertTrue(prompt["initial"])
            self.assertEqual(answer["value"], prompt["initial"] + prompt["final"])

    def test_deterministic_with_seed(self):
        first = pinyin.generate_items(random.Random("x"), 2, 6)
        second = pinyin.generate_items(random.Random("x"), 2, 6)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
