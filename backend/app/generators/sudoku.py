"""数独的生成、求解与唯一解校验，支持 4×4、6×6、9×9。"""

# 阶数 -> (宫行数, 宫列数)
BOXES = {4: (2, 2), 6: (2, 3), 9: (3, 3)}

# 难度 -> (阶数, 目标提示数)
LEVELS = {
    1: (4, 9),   # 4×4 简单
    2: (4, 7),   # 4×4 中等
    3: (4, 5),   # 4×4 挑战
    4: (6, 20),  # 6×6 简单
    5: (6, 14),  # 6×6 中等
    6: (9, 40),  # 9×9 简单
    7: (9, 30),  # 9×9 中等
}
DEFAULT_LEVEL = 1
MAX_LEVEL = max(LEVELS)


def level_info(level):
    """返回 (阶数, 目标提示数)。"""
    return LEVELS.get(level, LEVELS[DEFAULT_LEVEL])


def _candidates(grid, pos, size, box_rows, box_cols):
    row, col = divmod(pos, size)
    used = set(grid[row * size:(row + 1) * size])
    used.update(grid[col::size])
    top = (row // box_rows) * box_rows
    left = (col // box_cols) * box_cols
    for r in range(top, top + box_rows):
        for c in range(left, left + box_cols):
            used.add(grid[r * size + c])
    return [d for d in range(1, size + 1) if d not in used]


def _best_empty(grid, size, box_rows, box_cols):
    best = -1
    best_candidates = None
    for pos in range(size * size):
        if grid[pos] == 0:
            candidates = _candidates(grid, pos, size, box_rows, box_cols)
            if best_candidates is None or len(candidates) < len(best_candidates):
                best = pos
                best_candidates = candidates
                if not candidates:
                    break
    return best, best_candidates


def count_solutions(grid, limit=2):
    """统计解的数量，最多数到 limit（用于唯一解校验）。"""
    size = int(len(grid) ** 0.5)
    box_rows, box_cols = BOXES[size]
    work = list(grid)
    count = [0]

    def search():
        pos, candidates = _best_empty(work, size, box_rows, box_cols)
        if pos == -1:
            count[0] += 1
            return
        for digit in candidates:
            work[pos] = digit
            search()
            work[pos] = 0
            if count[0] >= limit:
                return

    search()
    return count[0]


def solve(grid):
    """返回一个解，无解返回 None。"""
    size = int(len(grid) ** 0.5)
    box_rows, box_cols = BOXES[size]
    work = list(grid)

    def search():
        pos, candidates = _best_empty(work, size, box_rows, box_cols)
        if pos == -1:
            return list(work)
        for digit in candidates:
            work[pos] = digit
            found = search()
            if found:
                return found
            work[pos] = 0
        return None

    return search()


def is_valid_solution(grid):
    size = int(len(grid) ** 0.5)
    if size not in BOXES or len(grid) != size * size:
        return False
    if any(d not in range(1, size + 1) for d in grid):
        return False
    box_rows, box_cols = BOXES[size]
    expected = set(range(1, size + 1))
    for i in range(size):
        if set(grid[i * size:(i + 1) * size]) != expected:
            return False
        if set(grid[i::size]) != expected:
            return False
    for top in range(0, size, box_rows):
        for left in range(0, size, box_cols):
            cells = [
                grid[r * size + c]
                for r in range(top, top + box_rows)
                for c in range(left, left + box_cols)
            ]
            if set(cells) != expected:
                return False
    return True


def generate_solution(rng, size=4):
    """随机变换行、列、数字，生成一个合法终盘。"""
    box_rows, box_cols = BOXES[size]
    base = [
        (r * box_cols + r // box_rows + c) % size + 1
        for r in range(size)
        for c in range(size)
    ]

    bands = [list(range(i, i + box_rows)) for i in range(0, size, box_rows)]
    rng.shuffle(bands)
    rows = []
    for band in bands:
        inner = list(band)
        rng.shuffle(inner)
        rows.extend(inner)

    stacks = [list(range(i, i + box_cols)) for i in range(0, size, box_cols)]
    rng.shuffle(stacks)
    cols = []
    for stack in stacks:
        inner = list(stack)
        rng.shuffle(inner)
        cols.extend(inner)

    digits = list(range(1, size + 1))
    rng.shuffle(digits)

    grid = [0] * (size * size)
    for r in range(size):
        for c in range(size):
            grid[r * size + c] = digits[base[rows[r] * size + cols[c]] - 1]
    return grid


def generate_puzzle(rng, level=DEFAULT_LEVEL):
    """生成 (puzzle, solution)，puzzle 保证唯一解。"""
    size, target_givens = level_info(level)
    solution = generate_solution(rng, size)
    puzzle = list(solution)
    positions = list(range(size * size))
    rng.shuffle(positions)
    removed = 0
    for pos in positions:
        if size * size - removed <= target_givens:
            break
        backup = puzzle[pos]
        puzzle[pos] = 0
        if count_solutions(puzzle, 2) == 1:
            removed += 1
        else:
            puzzle[pos] = backup
    return puzzle, solution
