"""从 hanzi-writer-data 生成前端笔顺数据（frontend/hanzi-data.js）。

用法：
    npm install hanzi-writer-data
    python scripts/build_hanzi_data.py node_modules/hanzi-writer-data

数据来源：Make Me a Hanzi（源自 Arphic 字体，Arphic Public License），
经 hanzi-writer-data 打包。再分发时请保留 licenses/ARPHICPL.TXT。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.generators.literacy import CHAR_BANK  # noqa: E402
from app.generators.poem import POEMS  # noqa: E402

HEADER = "/* 笔顺数据：Make Me a Hanzi / hanzi-writer-data，Arphic Public License（见 licenses/ARPHICPL.TXT） */\n"


def all_characters():
    """识字字表 + 古诗里出现的所有汉字。"""
    chars = list(CHAR_BANK)
    for poem in POEMS:
        for line in poem["lines"]:
            for char in line:
                if "\u4e00" <= char <= "\u9fff":
                    chars.append(char)
    return list(dict.fromkeys(chars))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    source = Path(sys.argv[1])
    data = {}
    missing = []
    for char in all_characters():
        path = source / (char + ".json")
        if not path.exists():
            missing.append(char)
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        data[char] = {"strokes": payload["strokes"]}

    target = ROOT / "frontend" / "hanzi-data.js"
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    target.write_text(HEADER + "window.HANZI_DATA = " + body + ";\n", encoding="utf-8")
    print("已写入 %s：%d 个字，%.0f KB" % (target, len(data), target.stat().st_size / 1024))
    bank_missing = [char for char in missing if char in CHAR_BANK]
    poem_missing = [char for char in missing if char not in CHAR_BANK]
    if poem_missing:
        print("古诗中这些字暂无笔顺数据（点开只显示大字）: %s" % " ".join(poem_missing))
    if bank_missing:
        print("字表缺少笔顺数据（请从字表删除或补充）: %s" % " ".join(bank_missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
