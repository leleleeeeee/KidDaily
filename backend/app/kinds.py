"""题型元数据单一来源。

难度上限、默认题量、三档题量和每种题型允许的最大题量只在这里定义。
service 的出题解析、server 的保存校验和前端经 /api/meta 拿到的选项
都从这里读，避免四处各写一份清单后互相漂移。

前端的显示文案（如难度名）也在这里给出，页面上的下拉选项由前端
按本模块返回的 meta 渲染。
"""

from .generators import english, math_gen, pinyin, sudoku

# 每种页面题型的难度最大值（数学/数独是数值等级，拼音/英语是题型编号）
MAX_LEVELS = {
    "math": math_gen.MAX_LEVEL,
    "sudoku": sudoku.MAX_LEVEL,
    "pinyin": pinyin.MAX_LEVEL,
    "english": english.MAX_LEVEL,
}

# 每种题目的默认数量（页面(kind) -> 题数）。chinese 页面展开为 literacy/poem
DEFAULT_COUNTS = {
    "math": 12,
    "sudoku": 2,
    "literacy": 8,
    "poem": 1,
    "pinyin": 10,
    "english": 10,
}

# 家长编排里每种题型数量的三档：短时间 / 中时间（默认）/ 长时间
COUNT_TIERS = {
    "math": [9, 12, 15],
    "sudoku": [1, 2, 3],
    "chinese": [4, 8, 12],
    "pinyin": [6, 10, 15],
    "english": [6, 10, 15],
}

COUNT_UNITS = {
    "math": "题",
    "sudoku": "盘",
    "chinese": "个字",
    "pinyin": "题",
    "english": "题",
}

# 保存编排时每种题型允许的最大题量；chinese 走通用上限 20
MAX_COUNTS = {
    "math": 15,
    "sudoku": 3,
    "pinyin": 15,
    "english": 15,
    "chinese": 20,
}

# 数学题量必须落在这些值里（3 的倍数）
MATH_COUNTS = (3, 6, 9, 12, 15)

AUTO_LABELS = {
    "auto": "随机难度",
    "math": "随机难度",
    "sudoku": "随机难度",
    "chinese": "随机",
    "pinyin": "随机题型",
    "english": "随机题型",
}

KIND_LABELS = {
    "math": "数学",
    "sudoku": "数独",
    "chinese": "语文",
    "pinyin": "拼音",
    "english": "英语",
}


def _levels(kind):
    if kind == "math":
        return [
            {"value": str(level), "label": "%d 以内" % limit}
            for level, limit in sorted(math_gen.LEVELS.items())
        ]
    if kind == "sudoku":
        return [
            {"value": str(level), "label": "%dx%d" % (size, size)}
            for level, (size, _range) in sorted(sudoku.LEVELS.items())
        ]
    if kind == "chinese":
        return [
            {"value": "literacy", "label": "识字"},
            {"value": "poem", "label": "古诗抄写"},
        ]
    if kind == "pinyin":
        return [
            {"value": str(level), "label": label}
            for level, label in sorted(pinyin.LEVELS.items())
        ]
    if kind == "english":
        return [
            {"value": str(level), "label": label}
            for level, label in sorted(english.LEVELS.items())
        ]
    return []


def meta():
    """前端渲染选项所需的全部题型信息（不含任何题目内容）。"""
    kinds = []
    for kind, label in KIND_LABELS.items():
        kinds.append({
            "kind": kind,
            "label": label,
            "auto_label": AUTO_LABELS[kind],
            "levels": _levels(kind),
            "tiers": COUNT_TIERS.get(kind),
            "unit": COUNT_UNITS.get(kind, "题"),
            "default_count": DEFAULT_COUNTS.get(kind) or DEFAULT_COUNTS.get("literacy"),
        })
    return {"kinds": kinds, "auto_label": AUTO_LABELS["auto"]}
