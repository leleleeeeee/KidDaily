"""拼音练习：字母认读、声调、拼读，以及跟读与书写。"""

INITIALS = [
    ("b", "玻"), ("p", "坡"), ("m", "摸"), ("f", "佛"), ("d", "得"), ("t", "特"),
    ("n", "讷"), ("l", "勒"), ("g", "哥"), ("k", "科"), ("h", "喝"), ("j", "基"),
    ("q", "欺"), ("x", "希"), ("zh", "知"), ("ch", "吃"), ("sh", "诗"), ("r", "日"),
    ("z", "资"), ("c", "雌"), ("s", "思"), ("y", "衣"), ("w", "乌"),
]

FINALS = [
    ("a", "啊"), ("o", "喔"), ("e", "鹅"), ("i", "衣"), ("u", "乌"), ("ü", "迂"),
    ("ai", "哀"), ("ei", "诶"), ("ui", "威"), ("ao", "凹"), ("ou", "欧"), ("iu", "优"),
    ("ie", "耶"), ("üe", "约"), ("er", "儿"), ("an", "安"), ("en", "恩"), ("in", "因"),
    ("un", "温"), ("ün", "晕"), ("ang", "昂"), ("ing", "英"),
]

SYLLABLES = [
    "ba", "bo", "bi", "bu", "pa", "po", "pi", "pu", "ma", "mo", "mi", "mu",
    "fa", "fo", "fu", "da", "de", "di", "du", "ta", "te", "ti", "tu",
    "na", "ne", "ni", "nu", "la", "le", "li", "lu",
    "ga", "ge", "gu", "ka", "ke", "ku", "ha", "he", "hu",
    "ji", "ju", "qi", "qu", "xi", "xu",
    "zha", "zhe", "zhi", "zhu", "cha", "che", "chi", "chu",
    "sha", "she", "shi", "shu", "ra", "re", "ri", "ru",
    "za", "ze", "zi", "zu", "ca", "ce", "ci", "cu",
    "sa", "se", "si", "su", "ya", "ye", "yi", "yu", "wa", "wo", "wu",
]

TONE_NAMES = ("一声", "二声", "三声", "四声")

TONES = [
    ("mā", "一声"), ("má", "二声"), ("mǎ", "三声"), ("mà", "四声"),
    ("bā", "一声"), ("bá", "二声"), ("bǎ", "三声"), ("bà", "四声"),
    ("huā", "一声"), ("huá", "二声"), ("huǎ", "三声"), ("huà", "四声"),
    ("yī", "一声"), ("yí", "二声"), ("yǐ", "三声"), ("yì", "四声"),
]

LEVELS = {
    1: "声母认读",
    2: "韵母认读",
    3: "声调",
    4: "拼读",
    5: "跟读",
    6: "书写",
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


def _initial_item(rng):
    letter, sound = rng.choice(INITIALS)
    options = _options(rng, letter, [item[0] for item in INITIALS])
    return (
        {"type": "initial_sound", "speech": sound, "options": options},
        {"value": letter},
    )


def _final_item(rng):
    final, sound = rng.choice(FINALS)
    options = _options(rng, sound, [item[1] for item in FINALS])
    return (
        {"type": "final_name", "final": final, "options": options},
        {"value": sound},
    )


def _tone_item(rng):
    syllable, tone = rng.choice(TONES)
    options = list(TONE_NAMES)
    rng.shuffle(options)
    return (
        {"type": "tone", "syllable": syllable, "options": options},
        {"value": tone},
    )


def _blend_item(rng):
    syllable = rng.choice(SYLLABLES)
    initials = sorted(INITIALS, key=lambda item: -len(item[0]))
    initial = next((value for value, _ in initials if syllable.startswith(value)), "")
    final = syllable[len(initial):]
    same_initial = [item for item in SYLLABLES if item.startswith(initial) and item != syllable]
    options = _options(rng, syllable, same_initial)
    return (
        {"type": "blend", "initial": initial, "final": final, "options": options},
        {"value": syllable},
    )


def _auto_item(rng, level, index):
    if level <= 1:
        return _initial_item(rng) if index % 2 == 0 else _final_item(rng)
    if level == 2:
        return _tone_item(rng)
    return _blend_item(rng)


def _read_item(rng):
    if rng.random() < 0.5:
        text, speech = rng.choice(INITIALS)
    else:
        text, speech = rng.choice(FINALS)
    return (
        {"type": "read", "text": text, "speech": speech, "chinese": speech},
        {"value": "ok"},
    )


def _write_item(rng, count=3):
    letters = [item[0] for item in INITIALS] + [item[0] for item in FINALS]
    picked = []
    while len(picked) < count:
        value = rng.choice(letters)
        if value not in picked:
            picked.append(value)
    return ({"type": "write", "text": picked}, {"value": "ok"})


# 每种题型一个生成器，一页只练一种
GENERATORS = {
    1: _initial_item,
    2: _final_item,
    3: _tone_item,
    4: _blend_item,
    5: _read_item,
}


def generate_items(rng, level=DEFAULT_LEVEL, count=6):
    """生成一页拼音练习：只包含一种题型。"""
    count = max(1, int(count))
    if level == 6:
        # 书写页：一张卡片写几个字母
        return [_write_item(rng, min(4, count))]
    make = GENERATORS.get(level, _initial_item)
    return [make(rng) for _ in range(count)]
