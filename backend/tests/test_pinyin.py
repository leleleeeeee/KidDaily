import random
import unittest

from app.generators import pinyin


class PinyinTest(unittest.TestCase):
    def test_each_level_is_single_type(self):
        rng = random.Random(3)
        expected = {
            1: "initial_sound",
            2: "final_name",
            3: "tone",
            4: "blend",
            5: "read",
            6: "write",
        }
        for level, item_type in expected.items():
            items = pinyin.generate_items(rng, level, 5)
            if level == 6:
                self.assertEqual(len(items), 1)
                self.assertEqual(items[0][0]["type"], "write")
                self.assertLessEqual(len(items[0][0]["text"]), 4)
            else:
                self.assertEqual(len(items), 5)
                for prompt, answer in items:
                    self.assertEqual(prompt["type"], item_type)
                    if item_type != "read":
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
