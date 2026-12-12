import random
import unittest

from app.generators import sudoku


class SudokuTest(unittest.TestCase):
    def test_generated_solutions_are_valid(self):
        rng = random.Random(42)
        for _ in range(100):
            grid = sudoku.generate_solution(rng)
            self.assertTrue(sudoku.is_valid_solution(grid))

    def test_puzzles_have_unique_solution(self):
        rng = random.Random(2024)
        for level in (1, 2, 3):
            for _ in range(30):
                puzzle, solution = sudoku.generate_puzzle(rng, level)
                self.assertEqual(sudoku.count_solutions(puzzle, 2), 1)
                self.assertEqual(sudoku.solve(puzzle), solution)
                for given, actual in zip(puzzle, solution):
                    self.assertIn(given, (0, actual))

    def test_empty_grid_has_many_solutions(self):
        empty = [0] * sudoku.CELLS
        self.assertEqual(sudoku.count_solutions(empty, 2), 2)
        self.assertIsNotNone(sudoku.solve(empty))

    def test_invalid_solution_rejected(self):
        bad = [1] * sudoku.CELLS
        self.assertFalse(sudoku.is_valid_solution(bad))


if __name__ == "__main__":
    unittest.main()
