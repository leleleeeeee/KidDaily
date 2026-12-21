import random
import unittest

from app.generators import english


class EnglishTest(unittest.TestCase):
    def test_each_level_is_single_type(self):
        rng = random.Random(11)
        expected = {
            1: "match_case",
            2: "missing_letter",
            3: "listen_letter",
            4: "picture_word",
            5: "missing_word_letter",
            6: "read",
            7: "write",
            8: "read",
            9: "read",
        }
        for level, item_type in expected.items():
            items = english.generate_items(rng, level, 5)
            if level == 7:
                self.assertEqual(len(items), 1)
                self.assertEqual(items[0][0]["type"], "write")
            else:
                self.assertEqual(len(items), 5)
                for prompt, answer in items:
                    self.assertEqual(prompt["type"], item_type)
                    if item_type != "read":
                        self.assertIn(answer["value"], prompt["options"])

    def test_words_have_details(self):
        for word, emoji, chinese, ipa in english.WORDS:
            self.assertTrue(word.islower())
            self.assertTrue(emoji)
            self.assertTrue(chinese)
            self.assertTrue(ipa)

    def test_options_are_unique(self):
        rng = random.Random(2)
        for _ in range(100):
            prompt, _ = english._picture_word(rng)
            self.assertEqual(len(prompt["options"]), len(set(prompt["options"])))

    def test_phonetic_items_have_no_chinese(self):
        # 音标学习只显示音标与例词，不含中文说明
        rng = random.Random(5)
        items = english.generate_items(rng, 9, 20)
        seen = set()
        for prompt, _ in items:
            self.assertNotIn("chinese", prompt)
            self.assertTrue(prompt["text"].startswith("/"))
            self.assertTrue(prompt["example"])
            seen.add(prompt["text"])
        self.assertGreater(len(seen), 5)

    def test_deterministic_with_seed(self):
        first = english.generate_items(random.Random("x"), 1, 6)
        second = english.generate_items(random.Random("x"), 1, 6)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
