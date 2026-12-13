"""英语练习：字母、单词认读，以及跟读与书写。"""

import string

ALPHABET = list(string.ascii_uppercase)

# 单词配老版本系统也支持的常见 emoji
WORDS = [
    ("apple", "🍎"), ("banana", "🍌"), ("cat", "🐱"), ("dog", "🐶"), ("fish", "🐟"),
    ("grape", "🍇"), ("horse", "🐴"), ("pig", "🐷"), ("rabbit", "🐰"), ("star", "⭐"),
    ("tree", "🌳"), ("umbrella", "☂️"), ("water", "💧"), ("box", "📦"), ("cow", "🐮"),
    ("chicken", "🐔"), ("car", "🚗"), ("house", "🏠"), ("sun", "☀️"), ("moon", "🌙"),
    ("heart", "❤️"), ("flower", "🌸"), ("cloud", "☁️"), ("book", "📖"),
]

LEVELS = {
    1: "大小写配对",
    2: "字母顺序",
    3: "听音选字母",
    4: "看图选词",
    5: "单词缺字母",
    6: "跟读",
    7: "书写",
}
DEFAULT_LEVEL = 1
MAX_LEVEL = max(LEVELS)


def _options(rng, correct, pool, count=3):
    choices = [correct]
    candidates = list(pool)
    rng.shuffle(candidates)
    for value in candidates:
        if len(choices) >= count:
            break
        if value not in choices:
            choices.append(value)
    rng.shuffle(choices)
    return choices


def _match_case(rng):
    letter = rng.choice(ALPHABET)
    options = _options(rng, letter.lower(), [item.lower() for item in ALPHABET])
    return (
        {"type": "match_case", "letter": letter, "options": options},
        {"value": letter.lower()},
    )


def _missing_letter(rng):
    start = rng.randint(0, len(ALPHABET) - 4)
    sequence = [ALPHABET[start + i].lower() for i in range(4)]
    answer = sequence[2]
    sequence[2] = "_"
    options = _options(rng, answer, [item.lower() for item in ALPHABET])
    return (
        {"type": "missing_letter", "sequence": sequence, "options": options},
        {"value": answer},
    )


def _listen_letter(rng):
    letter = rng.choice(ALPHABET)
    options = _options(rng, letter, ALPHABET)
    return (
        {"type": "listen_letter", "speech": letter, "options": options},
        {"value": letter},
    )


def _picture_word(rng):
    word, emoji = rng.choice(WORDS)
    options = _options(rng, word, [item for item, _ in WORDS])
    return (
        {"type": "picture_word", "emoji": emoji, "options": options},
        {"value": word},
    )


def _missing_word_letter(rng):
    word, emoji = rng.choice(WORDS)
    position = rng.randrange(len(word))
    answer = word[position]
    masked = word[:position] + "_" + word[position + 1:]
    options = _options(rng, answer, list(string.ascii_lowercase))
    return (
        {"type": "missing_word_letter", "word": masked, "emoji": emoji, "options": options},
        {"value": answer},
    )


def _read_item(rng):
    if rng.random() < 0.5:
        letter = rng.choice(ALPHABET)
        return ({"type": "read", "text": letter, "speech": letter}, {"value": "ok"})
    word, _ = rng.choice(WORDS)
    return ({"type": "read", "text": word, "speech": word}, {"value": "ok"})


def _write_item(rng, count=4):
    pool = ALPHABET + [item.lower() for item in ALPHABET]
    picked = []
    while len(picked) < count:
        value = rng.choice(pool)
        if value not in picked:
            picked.append(value)
    return ({"type": "write", "text": picked}, {"value": "ok"})


# 每种题型一个生成器，一页只练一种
GENERATORS = {
    1: _match_case,
    2: _missing_letter,
    3: _listen_letter,
    4: _picture_word,
    5: _missing_word_letter,
    6: _read_item,
}


def generate_items(rng, level=DEFAULT_LEVEL, count=6):
    """生成一页英语练习：只包含一种题型。"""
    count = max(1, int(count))
    if level == 7:
        # 书写页：一张卡片写几个字母
        return [_write_item(rng, min(4, count))]
    make = GENERATORS.get(level, _match_case)
    return [make(rng) for _ in range(count)]
