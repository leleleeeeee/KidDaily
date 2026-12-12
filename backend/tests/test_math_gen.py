import random
import unittest

from app.generators import math_gen


class MathGeneratorTest(unittest.TestCase):
    def test_answers_are_always_correct(self):
        rng = random.Random(1234)
        for level in (1, 2, 3):
            for _ in range(3000):
                prompt, answer = math_gen.generate(rng, level)
                a, b, op = prompt["a"], prompt["b"], prompt["op"]
                expected = a + b if op == "+" else a - b
                self.assertEqual(expected, answer["value"])
                self.assertGreaterEqual(answer["value"], 1)

    def test_ranges(self):
        rng = random.Random(99)
        for level, limit in ((1, 10), (2, 20), (3, 20)):
            for _ in range(2000):
                prompt, _ = math_gen.generate(rng, level)
                self.assertLessEqual(prompt["a"], limit)
                self.assertLessEqual(prompt["b"], limit)
                if prompt["op"] == "+":
                    self.assertLessEqual(prompt["a"] + prompt["b"], limit)

    def test_level2_has_no_carry_or_borrow(self):
        rng = random.Random(7)
        for _ in range(2000):
            prompt, _ = math_gen.generate(rng, 2)
            if prompt["op"] == "+":
                self.assertLess(prompt["a"] % 10 + prompt["b"] % 10, 10)
            else:
                self.assertGreaterEqual(prompt["a"] % 10, prompt["b"] % 10)

    def test_exclude_avoids_duplicates(self):
        rng = random.Random(1)
        prompt, _ = math_gen.generate(rng, 1)
        key = (prompt["a"], prompt["op"], prompt["b"])
        for _ in range(50):
            other, _ = math_gen.generate(rng, 1, {key})
            self.assertNotEqual((other["a"], other["op"], other["b"]), key)


if __name__ == "__main__":
    unittest.main()
