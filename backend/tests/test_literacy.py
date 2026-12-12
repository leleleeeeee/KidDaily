import random
import unittest

from app.generators import literacy


class LiteracyTest(unittest.TestCase):
    def test_bank_is_consistent(self):
        chars = [entry["char"] for entry in literacy.CHAR_BANK]
        self.assertEqual(len(chars), len(set(chars)))
        for entry in literacy.CHAR_BANK:
            self.assertTrue(entry["pinyin"])
            self.assertNotIn(" ", entry["pinyin"])

    def test_generate_items_are_unambiguous(self):
        rng = random.Random(7)
        for _ in range(300):
            items = literacy.generate_items(rng, 6)
            self.assertEqual(len(items), 6)
            types = set()
            for prompt, answer in items:
                types.add(prompt["type"])
                options = prompt["options"]
                self.assertEqual(len(options), literacy.OPTIONS)
                self.assertEqual(len(options), len(set(options)))
                self.assertIn(answer["value"], options)
                if prompt["type"] == "pinyin_to_char":
                    for option in options:
                        if option == answer["value"]:
                            continue
                        self.assertNotEqual(literacy.BY_CHAR[option]["pinyin"], prompt["pinyin"])
                else:
                    self.assertEqual(literacy.BY_CHAR[prompt["char"]]["pinyin"], answer["value"])
            self.assertEqual(types, {"char_to_pinyin", "pinyin_to_char"})

    def test_deterministic_with_seed(self):
        first = literacy.generate_items(random.Random("seed"), 6)
        second = literacy.generate_items(random.Random("seed"), 6)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
