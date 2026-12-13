"""周中学习主题：每周一个主题，把一套内容分配到 5 天，保证一周学完。

内容池按 ISO 周随机打乱，同一周内固定；每天取其中一段，
所以周一至周五合起来恰好覆盖本周全部内容。
"""

import datetime as dt
import random

from .generators import english, literacy, pinyin

DAYS = 5
DEFAULT_KEY = "pinyin_final"


def _pinyin_item(letter, sound):
    return (
        {"type": "read", "text": letter, "speech": sound, "chinese": sound},
        {"value": "ok"},
    )


def _letter_item(letter):
    word, emoji = english.LETTER_EXAMPLES[letter]
    return (
        {
            "type": "read",
            "text": letter + " " + letter.lower(),
            "ipa": english.LETTER_IPA[letter],
            "example": emoji + " " + word,
            "speech": letter + ", " + word,
        },
        {"value": "ok"},
    )


def _phonetic_item(entry):
    symbol, word, emoji, note = entry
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


def _literacy_item(char):
    return ({"char": char, "words": literacy.WORDS[char]}, {"value": char})


def _make_pinyin(rng, entry):
    return _pinyin_item(entry[0], entry[1])


def _make_letter(rng, entry):
    return _letter_item(entry)


def _make_phonetic(rng, entry):
    return _phonetic_item(entry)


def _make_literacy(rng, entry):
    return _literacy_item(entry)


CURRICULA = {
    "pinyin_initial": {
        "name": "拼音声母",
        "kind": "pinyin",
        "pool": list(pinyin.INITIALS),
        "make": _make_pinyin,
        "write": True,
    },
    "pinyin_final": {
        "name": "拼音韵母",
        "kind": "pinyin",
        "pool": list(pinyin.FINALS),
        "make": _make_pinyin,
        "write": True,
    },
    "english_letter": {
        "name": "英语字母",
        "kind": "english",
        "pool": list(english.ALPHABET),
        "make": _make_letter,
        "write": True,
    },
    "phonetic": {
        "name": "英语音标",
        "kind": "english",
        "pool": list(english.PHONETICS),
        "make": _make_phonetic,
        "write": False,
    },
    "literacy": {
        "name": "识字",
        "kind": "literacy",
        "pool": list(literacy.CHAR_BANK),
        "make": _make_literacy,
        "write": False,
        "week_size": 40,
    },
}


def distribute(total, days=DAYS):
    """把 total 个内容尽量平均分到各天。"""
    base, extra = divmod(total, days)
    return [base + (1 if index < extra else 0) for index in range(days)]


def week_seed(key, date):
    iso = date.isocalendar()
    return "curriculum:%s:%d-%d" % (key, iso[0], iso[1])


def day_items(key, day):
    """返回某天应学习的条目（Prompt, Answer 列表）。"""
    entry = CURRICULA.get(key) or CURRICULA[DEFAULT_KEY]
    date = dt.date.fromisoformat(day)
    weekday = date.weekday()
    if weekday >= DAYS:
        weekday = 0
    rng = random.Random(week_seed(key, date))
    pool = list(entry["pool"])
    rng.shuffle(pool)
    if entry.get("week_size"):
        pool = pool[:entry["week_size"]]
    sizes = distribute(len(pool))
    start = sum(sizes[:weekday])
    chunk = pool[start:start + sizes[weekday]]

    items = [entry["make"](rng, value) for value in chunk]
    if entry.get("write") and chunk:
        letters = [value[0] for value in chunk][:3]
        if letters:
            items.append(({"type": "write", "text": letters}, {"value": "ok"}))
    return items


def week_overview(key, day):
    """给家长端展示：本周总内容量与每天分配。"""
    entry = CURRICULA.get(key) or CURRICULA[DEFAULT_KEY]
    date = dt.date.fromisoformat(day)
    rng = random.Random(week_seed(key, date))
    pool = list(entry["pool"])
    rng.shuffle(pool)
    if entry.get("week_size"):
        pool = pool[:entry["week_size"]]
    return {
        "name": entry["name"],
        "total": len(pool),
        "per_day": distribute(len(pool)),
    }
