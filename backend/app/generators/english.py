"""英语练习：字母、单词认读，以及跟读与书写。"""

import string

ALPHABET = list(string.ascii_uppercase)

# 字母名称的音标
LETTER_IPA = {
    "A": "eɪ", "B": "biː", "C": "siː", "D": "diː", "E": "iː", "F": "ef",
    "G": "dʒiː", "H": "eɪtʃ", "I": "aɪ", "J": "dʒeɪ", "K": "keɪ", "L": "el",
    "M": "em", "N": "en", "O": "əʊ", "P": "piː", "Q": "kjuː", "R": "ɑː",
    "S": "es", "T": "tiː", "U": "juː", "V": "viː", "W": "ˈdʌbljuː",
    "X": "eks", "Y": "waɪ", "Z": "ziː",
}

# 单词配老版本系统也支持的常见 emoji：(单词, emoji, 中文, 音标)
WORDS = [
    ("apple", "🍎", "苹果", "ˈæpl"), ("banana", "🍌", "香蕉", "bəˈnɑːnə"),
    ("cat", "🐱", "猫", "kæt"), ("dog", "🐶", "狗", "dɒɡ"),
    ("fish", "🐟", "鱼", "fɪʃ"), ("grape", "🍇", "葡萄", "ɡreɪp"),
    ("horse", "🐴", "马", "hɔːs"), ("pig", "🐷", "猪", "pɪɡ"),
    ("rabbit", "🐰", "兔子", "ˈræbɪt"), ("star", "⭐", "星星", "stɑː"),
    ("tree", "🌳", "树", "triː"), ("umbrella", "☂️", "雨伞", "ʌmˈbrelə"),
    ("water", "💧", "水", "ˈwɔːtə"), ("box", "📦", "盒子", "bɒks"),
    ("cow", "🐮", "奶牛", "kaʊ"), ("chicken", "🐔", "鸡", "ˈtʃɪkɪn"),
    ("car", "🚗", "汽车", "kɑː"), ("house", "🏠", "房子", "haʊs"),
    ("sun", "☀️", "太阳", "sʌn"), ("moon", "🌙", "月亮", "muːn"),
    ("heart", "❤️", "心", "hɑːt"), ("flower", "🌸", "花", "ˈflaʊə"),
    ("cloud", "☁️", "云", "klaʊd"), ("book", "📖", "书", "bʊk"),
]

# 字母学习示例（emoji 选用旧系统也支持的字符）
LETTER_EXAMPLES = {
    "A": ("apple", "🍎"), "B": ("book", "📖"), "C": ("cat", "🐱"), "D": ("dog", "🐶"),
    "E": ("egg", "🥚"), "F": ("fish", "🐟"), "G": ("grape", "🍇"), "H": ("horse", "🐴"),
    "I": ("ice cream", "🍦"), "J": ("juice", "🍹"), "K": ("key", "🔑"), "L": ("lion", "🦁"),
    "M": ("moon", "🌙"), "N": ("nose", "👃"), "O": ("orange", "🍊"), "P": ("pig", "🐷"),
    "Q": ("queen", "👑"), "R": ("rabbit", "🐰"), "S": ("sun", "☀️"), "T": ("tree", "🌳"),
    "U": ("umbrella", "☂️"), "V": ("van", "🚐"), "W": ("water", "💧"), "X": ("box", "📦"),
    "Y": ("yellow", "💛"), "Z": ("zebra", "🦓"),
}

# 音标学习：(音标, 例词, emoji, 说明)
PHONETICS = [
    ("æ", "apple", "🍎", "短元音"),
    ("ɪ", "fish", "🐟", "短元音"),
    ("ɒ", "dog", "🐶", "短元音"),
    ("ʌ", "sun", "☀️", "短元音"),
    ("ə", "banana", "🍌", "弱读音"),
    ("ɑː", "car", "🚗", "长元音"),
    ("ɔː", "horse", "🐴", "长元音"),
    ("uː", "moon", "🌙", "长元音"),
    ("eɪ", "day", "☀️", "双元音"),
    ("aɪ", "my", "", "双元音"),
    ("əʊ", "go", "", "双元音"),
    ("aʊ", "cow", "🐮", "双元音"),
    ("p", "pen", "", "辅音"),
    ("b", "book", "📖", "辅音"),
    ("t", "tree", "🌳", "辅音"),
    ("d", "dog", "🐶", "辅音"),
    ("k", "cat", "🐱", "辅音"),
    ("f", "fish", "🐟", "辅音"),
    ("s", "sun", "☀️", "辅音"),
    ("m", "moon", "🌙", "辅音"),
]

LEVELS = {
    1: "大小写配对",
    2: "字母顺序",
    3: "听音选字母",
    4: "看图选词",
    5: "单词缺字母",
    6: "跟读",
    7: "书写",
    8: "字母学习",
    9: "音标学习",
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
    word, emoji, _, _ = rng.choice(WORDS)
    options = _options(rng, word, [item[0] for item in WORDS])
    return (
        {"type": "picture_word", "emoji": emoji, "options": options},
        {"value": word},
    )


def _missing_word_letter(rng):
    word, emoji, _, _ = rng.choice(WORDS)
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
        return (
            {"type": "read", "text": letter, "speech": letter, "ipa": LETTER_IPA[letter]},
            {"value": "ok"},
        )
    word, _, chinese, ipa = rng.choice(WORDS)
    return (
        {"type": "read", "text": word, "speech": word, "chinese": chinese, "ipa": ipa},
        {"value": "ok"},
    )


def _write_item(rng, count=4):
    pool = ALPHABET + [item.lower() for item in ALPHABET]
    picked = []
    while len(picked) < count:
        value = rng.choice(pool)
        if value not in picked:
            picked.append(value)
    return ({"type": "write", "text": picked}, {"value": "ok"})


def _learn_letter_item(rng):
    letter = rng.choice(ALPHABET)
    word, emoji = LETTER_EXAMPLES[letter]
    return (
        {
            "type": "read",
            "text": letter + " " + letter.lower(),
            "ipa": LETTER_IPA[letter],
            "example": emoji + " " + word,
            "speech": letter + ", " + word,
        },
        {"value": "ok"},
    )


def _learn_phonetic_item(rng):
    symbol, word, emoji, note = rng.choice(PHONETICS)
    example = ((emoji + " ") if emoji else "") + word
    return (
        {
            "type": "read",
            "text": "/" + symbol + "/",
            "chinese": note,
            "example": example,
            "speech": word,
        },
        {"value": "ok"},
    )


# 每种题型一个生成器，一页只练一种
GENERATORS = {
    1: _match_case,
    2: _missing_letter,
    3: _listen_letter,
    4: _picture_word,
    5: _missing_word_letter,
    6: _read_item,
    8: _learn_letter_item,
    9: _learn_phonetic_item,
}


def generate_items(rng, level=DEFAULT_LEVEL, count=6):
    """生成一页英语练习：只包含一种题型。"""
    count = max(1, int(count))
    if level == 7:
        # 书写页：一张卡片写几个字母
        return [_write_item(rng, min(4, count))]
    make = GENERATORS.get(level, _match_case)
    return [make(rng) for _ in range(count)]
