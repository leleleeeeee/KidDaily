"""幼小衔接识字题：看字选拼音 / 看拼音选字。

题库是内置的常用字表，每道题为三选一，答案由字表本身确定，保证正确。
"""

OPTIONS = 3
TYPES = ("char_to_pinyin", "pinyin_to_char")

# 常用字（幼小衔接），拼音带声调
CHAR_BANK = [
    {"char": "一", "pinyin": "yī"},
    {"char": "二", "pinyin": "èr"},
    {"char": "三", "pinyin": "sān"},
    {"char": "四", "pinyin": "sì"},
    {"char": "五", "pinyin": "wǔ"},
    {"char": "六", "pinyin": "liù"},
    {"char": "七", "pinyin": "qī"},
    {"char": "八", "pinyin": "bā"},
    {"char": "九", "pinyin": "jiǔ"},
    {"char": "十", "pinyin": "shí"},
    {"char": "人", "pinyin": "rén"},
    {"char": "口", "pinyin": "kǒu"},
    {"char": "手", "pinyin": "shǒu"},
    {"char": "足", "pinyin": "zú"},
    {"char": "大", "pinyin": "dà"},
    {"char": "小", "pinyin": "xiǎo"},
    {"char": "上", "pinyin": "shàng"},
    {"char": "下", "pinyin": "xià"},
    {"char": "山", "pinyin": "shān"},
    {"char": "水", "pinyin": "shuǐ"},
    {"char": "火", "pinyin": "huǒ"},
    {"char": "日", "pinyin": "rì"},
    {"char": "月", "pinyin": "yuè"},
    {"char": "田", "pinyin": "tián"},
    {"char": "土", "pinyin": "tǔ"},
    {"char": "石", "pinyin": "shí"},
    {"char": "天", "pinyin": "tiān"},
    {"char": "地", "pinyin": "dì"},
    {"char": "我", "pinyin": "wǒ"},
    {"char": "你", "pinyin": "nǐ"},
    {"char": "他", "pinyin": "tā"},
    {"char": "爸", "pinyin": "bà"},
    {"char": "妈", "pinyin": "mā"},
    {"char": "家", "pinyin": "jiā"},
    {"char": "花", "pinyin": "huā"},
    {"char": "草", "pinyin": "cǎo"},
    {"char": "树", "pinyin": "shù"},
    {"char": "木", "pinyin": "mù"},
    {"char": "牛", "pinyin": "niú"},
    {"char": "羊", "pinyin": "yáng"},
    {"char": "马", "pinyin": "mǎ"},
    {"char": "鸟", "pinyin": "niǎo"},
    {"char": "鱼", "pinyin": "yú"},
    {"char": "虫", "pinyin": "chóng"},
    {"char": "车", "pinyin": "chē"},
    {"char": "门", "pinyin": "mén"},
    {"char": "红", "pinyin": "hóng"},
    {"char": "黄", "pinyin": "huáng"},
    {"char": "蓝", "pinyin": "lán"},
    {"char": "绿", "pinyin": "lǜ"},
    {"char": "春", "pinyin": "chūn"},
    {"char": "夏", "pinyin": "xià"},
    {"char": "秋", "pinyin": "qiū"},
    {"char": "冬", "pinyin": "dōng"},
    {"char": "东", "pinyin": "dōng"},
    {"char": "南", "pinyin": "nán"},
    {"char": "西", "pinyin": "xī"},
    {"char": "北", "pinyin": "běi"},
    {"char": "早", "pinyin": "zǎo"},
    {"char": "晚", "pinyin": "wǎn"},
    {"char": "白", "pinyin": "bái"},
    {"char": "黑", "pinyin": "hēi"},
    {"char": "多", "pinyin": "duō"},
    {"char": "少", "pinyin": "shǎo"},
    {"char": "长", "pinyin": "cháng"},
    {"char": "短", "pinyin": "duǎn"},
    {"char": "高", "pinyin": "gāo"},
    {"char": "低", "pinyin": "dī"},
    {"char": "前", "pinyin": "qián"},
    {"char": "后", "pinyin": "hòu"},
    {"char": "左", "pinyin": "zuǒ"},
    {"char": "右", "pinyin": "yòu"},
    {"char": "里", "pinyin": "lǐ"},
    {"char": "外", "pinyin": "wài"},
    {"char": "出", "pinyin": "chū"},
    {"char": "入", "pinyin": "rù"},
    {"char": "来", "pinyin": "lái"},
    {"char": "去", "pinyin": "qù"},
    {"char": "好", "pinyin": "hǎo"},
    {"char": "新", "pinyin": "xīn"},
]

BY_CHAR = {entry["char"]: entry for entry in CHAR_BANK}


def generate_items(rng, count=6):
    """生成一页识字题，返回 [(prompt, answer), ...]。"""
    count = min(count, len(CHAR_BANK))
    pool = list(CHAR_BANK)
    rng.shuffle(pool)
    picked = pool[:count]
    items = []
    for index, entry in enumerate(picked):
        kind = TYPES[index % len(TYPES)]
        items.append(_make_item(rng, entry, kind))
    return items


def _make_item(rng, entry, kind):
    others = list(CHAR_BANK)
    rng.shuffle(others)

    if kind == "char_to_pinyin":
        options = [entry["pinyin"]]
        for other in others:
            if len(options) >= OPTIONS:
                break
            if other["pinyin"] in options:
                continue
            options.append(other["pinyin"])
        rng.shuffle(options)
        prompt = {"type": kind, "char": entry["char"], "options": options}
        return prompt, {"value": entry["pinyin"]}

    options = [entry["char"]]
    for other in others:
        if len(options) >= OPTIONS:
            break
        # 同音字会让题目出现两个正确答案，必须排除
        if other["pinyin"] == entry["pinyin"]:
            continue
        if other["char"] in options:
            continue
        options.append(other["char"])
    rng.shuffle(options)
    prompt = {"type": kind, "pinyin": entry["pinyin"], "options": options}
    return prompt, {"value": entry["char"]}
