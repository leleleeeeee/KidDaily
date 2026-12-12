"""4×4 数独（2×2 宫）的生成、求解与唯一解校验。"""

SIZE = 4
BOX = 2
CELLS = SIZE * SIZE

# 难度 -> 目标提示数（挖洞不一定总能达到目标，实际可能更多）
GIVENS_BY_LEVEL = {1: 9, 2: 7, 3: 5}


def _candidates(grid, pos):
    row, col = divmod(pos, SIZE)
    used = set(grid[row * SIZE:(row + 1) * SIZE])
    used.update(grid[col::SIZE])
    box_row = (row // BOX) * BOX
    box_col = (col // BOX) * BOX
    for r in range(box_row, box_row + BOX):
        for c in range(box_col, box_col + BOX):
            used.add(grid[r * SIZE + c])
    return [d for d in range(1, SIZE + 1) if d not in used]


def _best_empty(grid):
    best = -1
    best_candidates = None
    for pos in range(CELLS):
        if grid[pos] == 0:
            candidates = _candidates(grid, pos)
            if best_candidates is None or len(candidates) < len(best_candidates):
                best = pos
                best_candidates = candidates
                if not candidates:
                    break
    return best, best_candidates


def count_solutions(grid, limit=2):
    """统计解的数量，最多数到 limit（用于唯一解校验）。"""
    work = list(grid)
    count = [0]

    def search():
        pos, candidates = _best_empty(work)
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
    """返回一个解（长度为 16 的列表），无解返回 None。"""
    work = list(grid)

    def search():
        pos, candidates = _best_empty(work)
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
    if len(grid) != CELLS or any(d not in (1, 2, 3, 4) for d in grid):
        return False
    expected = set(range(1, SIZE + 1))
    for i in range(SIZE):
        if set(grid[i * SIZE:(i + 1) * SIZE]) != expected:
            return False
        if set(grid[i::SIZE]) != expected:
            return False
    for box_row in range(0, SIZE, BOX):
        for box_col in range(0, SIZE, BOX):
            cells = [
                grid[r * SIZE + c]
                for r in range(box_row, box_row + BOX)
                for c in range(box_col, box_col + BOX)
            ]
            if set(cells) != expected:
                return False
    return True


def _base_solution():
    return [
        1, 2, 3, 4,
        3, 4, 1, 2,
        2, 1, 4, 3,
        4, 3, 2, 1,
    ]


def generate_solution(rng):
    """通过行/列/数字置换和转置，随机生成一个合法终盘。"""
    bands = [[0, 1], [2, 3]]
    rng.shuffle(bands)
    rows = []
    for band in bands:
        inner = list(band)
        rng.shuffle(inner)
        rows.extend(inner)

    stacks = [[0, 1], [2, 3]]
    rng.shuffle(stacks)
    cols = []
    for stack in stacks:
        inner = list(stack)
        rng.shuffle(inner)
        cols.extend(inner)

    digits = [1, 2, 3, 4]
    rng.shuffle(digits)

    base = _base_solution()
    grid = [0] * CELLS
    for r in range(SIZE):
        for c in range(SIZE):
            grid[r * SIZE + c] = digits[base[rows[r] * SIZE + cols[c]] - 1]

    if rng.random() < 0.5:  # 转置
        grid = [grid[c * SIZE + r] for r in range(SIZE) for c in range(SIZE)]
    return grid


def generate_puzzle(rng, level=1):
    """生成 (puzzle, solution)，puzzle 保证唯一解。"""
    solution = generate_solution(rng)
    target_givens = GIVENS_BY_LEVEL.get(level, 9)
    puzzle = list(solution)
    positions = list(range(CELLS))
    rng.shuffle(positions)
    removed = 0
    for pos in positions:
        if CELLS - removed <= target_givens:
            break
        backup = puzzle[pos]
        puzzle[pos] = 0
        if count_solutions(puzzle, 2) == 1:
            removed += 1
        else:
            puzzle[pos] = backup
    return puzzle, solution
