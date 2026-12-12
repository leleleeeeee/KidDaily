"""20 以内加减法题目生成器。

难度等级见 LEVELS：数值上限越大、是否允许进位/退位不同。
"""

MAX_TRIES = 400

# 难度 -> (数值上限, 是否禁止进位/退位)
LEVELS = {
    1: (10, False),   # 10 以内
    2: (20, True),    # 20 以内，不进位 / 不退位
    3: (20, False),   # 20 以内，含进位 / 退位
    4: (50, True),    # 50 以内，不进位 / 不退位
    5: (100, True),   # 100 以内，不进位 / 不退位
    6: (100, False),  # 100 以内，含进位 / 退位
}
MIN_LEVEL = min(LEVELS)
MAX_LEVEL = max(LEVELS)
DEFAULT_LEVEL = 2


def generate(rng, level=DEFAULT_LEVEL, exclude=None):
    """生成一道数学题。

    返回 (prompt, answer)：
      prompt = {"a": int, "b": int, "op": "+" | "-"}
      answer = {"value": int}
    exclude 为当天已用过的 (a, op, b) 集合，用于避免重复出题。
    """
    exclude = exclude or set()
    limit, check_carry = LEVELS.get(level, LEVELS[DEFAULT_LEVEL])

    # 先尽量避开重复，实在避不开时允许重复
    for respect_exclude in (True, False):
        for _ in range(MAX_TRIES):
            op = rng.choice("+-")
            if op == "+":
                a = rng.randint(1, limit - 1)
                b = rng.randint(1, limit - a)
                value = a + b
                if check_carry and (a % 10) + (b % 10) >= 10:
                    continue
            else:
                a = rng.randint(2, limit)
                b = rng.randint(1, a - 1)
                value = a - b
                if check_carry and (a % 10) < (b % 10):
                    continue
            if respect_exclude and (a, op, b) in exclude:
                continue
            return {"a": a, "b": b, "op": op}, {"value": value}
    raise RuntimeError("无法生成数学题")
