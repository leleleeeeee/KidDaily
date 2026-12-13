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
    1: "字母",
    2: "单词",
    3: "综合",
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


def _auto_item(rng, level, index):
    if level <= 1:
        return [_match_case, _missing_letter, _listen_letter][index % 3](rng)
    if level == 2:
        return _picture_word(rng)
    return _picture_word(rng) if index % 2 == 0 else _missing_word_letter(rng)


def _read_item(rng):
    if rng.random() < 0.5:
        letter = rng.choice(ALPHABET)
        return ({"type": "read", "text": letter, "speech": letter}, {"value": "ok"})
    word, _ = rng.choice(WORDS)
    return ({"type": "read", "text": word, "speech": word}, {"value": "ok"})


def _write_item(rng):
    pool = ALPHABET + [item.lower() for item in ALPHABET]
    picked = []
    while len(picked) < 4:
        value = rng.choice(pool)
        if value not in picked:
            picked.append(value)
    return ({"type": "write", "text": picked}, {"value": "ok"})


def generate_items(rng, level=DEFAULT_LEVEL, count=6):
    """生成一页英语练习：若干选择题 + 跟读 + 书写。"""
    count = max(3, int(count))
    items = [_auto_item(rng, level, index) for index in range(count - 2)]
    items.append(_read_item(rng))
    items.append(_write_item(rng))
    return items
