import random
import unittest

from app.generators import sudoku


class SudokuTest(unittest.TestCase):
    def test_generated_solutions_are_valid(self):
        rng = random.Random(42)
        for size in (4, 6, 9):
            for _ in range(20):
                grid = sudoku.generate_solution(rng, size)
                self.assertTrue(sudoku.is_valid_solution(grid), "size %d" % size)

    def test_puzzles_have_unique_solution(self):
        rng = random.Random(2024)
        for level in sudoku.LEVELS:
            for _ in range(2):
                puzzle, solution = sudoku.generate_puzzle(rng, level)
                self.assertEqual(sudoku.count_solutions(puzzle, 2), 1, "level %d" % level)
                self.assertEqual(sudoku.solve(puzzle), solution)
                for given, actual in zip(puzzle, solution):
                    self.assertIn(given, (0, actual))

    def test_level_sizes(self):
        self.assertEqual(sudoku.level_info(1)[0], 4)
        self.assertEqual(sudoku.level_info(4)[0], 6)
        self.assertEqual(sudoku.level_info(6)[0], 9)

    def test_empty_grid_has_many_solutions(self):
        empty = [0] * 16
        self.assertEqual(sudoku.count_solutions(empty, 2), 2)
        self.assertIsNotNone(sudoku.solve(empty))

    def test_invalid_solution_rejected(self):
        self.assertFalse(sudoku.is_valid_solution([1] * 16))


if __name__ == "__main__":
    unittest.main()
