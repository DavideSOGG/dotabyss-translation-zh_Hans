#!/usr/bin/env python3
"""Rewrite traditional characters and Taiwan/Hong Kong vocabulary that survived
a traditional->simplified conversion, across every translation value in this
repo.

OpenCC converts characters, not words, and some imported text never went
through it at all. Two passes:

  CHAR_MAP  traditional (and Japanese-kanji) characters -> simplified
  WORDS     Taiwan/HK vocabulary -> mainland wording

Only values are touched, never the Japanese keys, in:

    translations/<section>/<lang>.json      flat maps
    translations/static/<lang>.json         {table: {field: {ja: zh}}}
    translations/novels/<id>/<lang>.json    flat maps

`m_ng_words` is skipped: its "translations" are the Japanese keywords
themselves and rewriting them would change what the filter matches.

Usage:
    python tools/fix_vocab.py --root . --dry-run    # report only
    python tools/fix_vocab.py --root .              # apply, then rebuild:
    #   python tools/build_static_from_m.py . zh_Hans
    #   python tools/build_manifest.py --root .
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Traditional -> simplified. Every entry must be unambiguous: the source
# character is never correct in simplified mainland text. Ambiguous ones
# (祇/祂/咥/凪 and Japanese-only kanji with no Chinese counterpart) are left
# alone on purpose.
CHAR_MAP: dict[str, str] = {
    "爾": "尔", "設": "设", "痺": "痹", "砲": "炮", "裝": "装", "続": "续",
    "間": "间", "佔": "占", "據": "据", "誇": "夸", "張": "张", "鏡": "镜",
    "迴": "回", "瞭": "了", "標": "标", "題": "题", "羈": "羁", "揹": "背",
    "個": "个", "睪": "睾", "絲": "丝", "庫": "库", "撃": "击", "亞": "亚",
    "奧": "奥", "婭": "娅", "頼": "赖", "団": "团", "魯": "鲁", "製": "制",
    "頭": "头", "參": "参", "賽": "赛", "牠": "它", "脳": "脑", "拡": "扩",
    "隠": "隐", "朧": "胧", "濱": "滨", "遊": "游", "雛": "雏", "搧": "扇",
    "員": "员", "覚": "觉", "戦": "战", "処": "处", "変": "变", "薬": "药",
    "気": "气", "児": "儿", "満": "满", "雑": "杂", "萊": "莱", "館": "馆",
    "連": "连", "幾": "几", "纜": "缆", "線": "线", "頂": "顶", "鐵": "铁",
    "麗": "丽", "衛": "卫", "勲": "勋", "貝": "贝", "災": "灾", "數": "数",
    "壊": "坏", "霊": "灵", "様": "样", "嬢": "娘", "仏": "佛", "円": "圆",
    "隷": "隶", "廃": "废", "択": "择", "権": "权", "亜": "亚", "歯": "齿",
    "汚": "污", "弾": "弹", "獣": "兽", "聴": "听", "恵": "惠", "遅": "迟",
    "剤": "剂", "賎": "贱", "嚢": "囊", "黒": "黑", "豊": "丰", "穣": "穰",
    "陽": "阳", "圖": "图", "們": "们", "眾": "众", "靈": "灵", "顧": "顾",
    "闆": "板", "鯊": "鲨", "魚": "鱼", "兩": "两", "傭": "佣", "輕": "轻",
    "焔": "焰", "瑪": "玛", "妳": "你", "簷": "檐", "幷": "并", "煉": "炼",
    "獄": "狱", "淵": "渊", "場": "场", "編": "编", "覗": "窥", "枠": "框",
    "茍": "苟", "欸": "诶", "伕": "夫",
}

# Deliberately conservative: only words whose mainland replacement is
# unambiguous in every context this game uses them in. Add with care — a wrong
# entry here rewrites good text in every table.
WORDS: dict[str, str] = {
    "透过": "通过",   # 透過
    "机率": "概率",   # 機率
    "登入": "登录",   # 登入
    "满足度": "满意度",  # 満足度：多数表已用「满意度」，少数上游写「满足度」
    # スタッフ：员工 是仓库主流（225 处），另两种写法散在同一条说明书里
    "工作人员": "员工",
    "职员": "员工",
    # ガチャ：主流写法是「抽卡」，另两种是同一批上游带进来的
    "转蛋": "抽卡",
    "扭蛋": "抽卡",
    # 無気力の厄災：直译「无气力」在中文里偏指体力不支，与「情欲・飢餓」那组的
    # 抽象名词命名也对不上；「倦怠」才是无所事事、提不起劲的意思
    "无气力之灾厄": "倦怠之灾厄",
    # 日文词/日文汉字词直接残留：这组都是单义词，任何语境下都只该是右边写法
    "水着": "泳装",   # 泳衣/水着
    "情热": "热情",   # 情熱：全仓库 800+ 处，均为直译残留
    "报导": "报道",   # 報導/报导：大陆规范用「报道」
    "随著": "随着",   # 台湾「著」，应为「着」
}

# Per-key wording, for one upstream that renders 絆 as 「好感度」 while the rest
# of the repo says 「羁绊」 (45 entries against that one). Keyed, not word-mapped
# on purpose: 好感 also shows up in story text where it is the right word.
KEY_OVERRIDES: dict[str, dict[str, str]] = {
    "ui_texts": {
        "絆": "羁绊",
        "絆Lv": "羁绊Lv",
        "絆Lv: {0}": "羁绊Lv: {0}",
        "絆Lv{0}": "羁绊Lv{0}",
        "絆Pt": "羁绊pt",
        "絆pt": "羁绊pt",
        "+絆pt{0}": "+羁绊pt{0}",
        "所持絆pt": "持有羁绊pt",
        "消費絆pt": "消耗羁绊pt",
        "絆pt増加": "羁绊pt增加",
        "絆ボーナス": "羁绊加成",
        "絆強化": "羁绊强化",
    },
}

TABLE = str.maketrans(CHAR_MAP)

SKIP_DIRS = {"manifest", "m_ng_words", "novels_evs_all", "novels_hmn_all",
             "novels_hmr_all", "novels_mas_all", "novels_men_all"}


def fix_value(value: str, ccounts: dict[str, int], wcounts: dict[str, int]) -> str:
    if any(ch in CHAR_MAP for ch in value):
        for ch in value:
            if ch in CHAR_MAP:
                ccounts[ch] += 1
        value = value.translate(TABLE)
    for bad, good in WORDS.items():
        if bad in value:
            wcounts[bad] += value.count(bad)
            value = value.replace(bad, good)
    return value


def fix_flat(obj: dict, ccounts: dict[str, int], wcounts: dict[str, int]) -> bool:
    changed = False
    for key, value in obj.items():
        if isinstance(value, str):
            new = fix_value(value, ccounts, wcounts)
            if new != value:
                obj[key] = new
                changed = True
    return changed


def fix_static(obj: dict, ccounts: dict[str, int], wcounts: dict[str, int]) -> bool:
    changed = False
    for table, fields in obj.items():
        # Same exception as the m_ng_words/ directory: its "translations" are
        # the Japanese keywords themselves, and the rebuild would undo us anyway.
        if table in SKIP_DIRS:
            continue
        if not isinstance(fields, dict):
            continue
        for sub in fields.values():
            if isinstance(sub, dict) and fix_flat(sub, ccounts, wcounts):
                changed = True
    return changed


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="only verify KEY_OVERRIDES, exit 1 on drift")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    if args.check:
        bad = []
        for section, table in KEY_OVERRIDES.items():
            path = trans / section / f"{args.lang}.json"
            try:
                obj = json.loads(path.read_bytes().decode("utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                continue
            for key, want in table.items():
                if key in obj and obj[key] != want:
                    bad.append(f"{section}: {key!r} -> {obj[key]!r}（应为 {want!r}）")
        if bad:
            print(f"逐 key 用词被改动 {len(bad)} 条：")
            for line in bad:
                print("  " + line)
            print("运行 python tools/fix_vocab.py --root . 修复。")
            return 1
        print("逐 key 用词：通过")
        return 0

    ccounts: dict[str, int] = {c: 0 for c in CHAR_MAP}
    wcounts: dict[str, int] = {w: 0 for w in WORDS}
    ovcounts: dict[str, int] = {k: 0 for t in KEY_OVERRIDES.values() for k in t}
    files_changed = 0
    per_dir: dict[str, int] = {}

    for path in sorted(trans.rglob(f"{args.lang}.json")):
        rel = path.relative_to(trans)
        if rel.parts[0] in SKIP_DIRS:
            continue
        try:
            obj = json.loads(path.read_bytes().decode("utf-8-sig"))
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        before = sum(ccounts.values()) + sum(wcounts.values()) + sum(ovcounts.values())
        if rel.parts[0] == "static":
            changed = fix_static(obj, ccounts, wcounts)
        else:
            changed = fix_flat(obj, ccounts, wcounts)
        for key, want in KEY_OVERRIDES.get(rel.parts[0], {}).items():
            if isinstance(obj.get(key), str) and obj[key] != want:
                obj[key] = want
                ovcounts[key] += 1
                changed = True
        delta = (sum(ccounts.values()) + sum(wcounts.values()) + sum(ovcounts.values())
                 - before)
        if delta:
            per_dir[rel.parts[0]] = per_dir.get(rel.parts[0], 0) + delta
        if changed:
            files_changed += 1
            if not args.dry_run:
                dump(path, obj)

    chars_hit = sum(ccounts.values())
    words_hit = sum(wcounts.values())
    ov_hit = sum(ovcounts.values())
    total = chars_hit + words_hit + ov_hit
    print(f"替换 {total} 处" + ("（dry-run，未写入）" if args.dry_run else "")
          + (f"，改动 {files_changed} 个文件" if not args.dry_run else ""))
    if chars_hit:
        top = sorted(((c, n) for c, n in ccounts.items() if n), key=lambda kv: -kv[1])
        print(f"  繁体字: {chars_hit} 处 / {len(top)} 个字")
        print("   " + "  ".join(f"{c}→{CHAR_MAP[c]}[{n}]" for c, n in top[:24]))
        if len(top) > 24:
            print(f"   … 另 {len(top)-24} 个字")
    if words_hit:
        print(f"  港台用词: {words_hit} 处")
        for word, n in wcounts.items():
            if n:
                print(f"   {word} -> {WORDS[word]}: {n} 处")
    if ov_hit:
        want = {k: v for t in KEY_OVERRIDES.values() for k, v in t.items()}
        print(f"  逐 key 用词: {ov_hit} 处")
        for key, n in ovcounts.items():
            if n:
                print(f"   {key} -> {want[key]}: {n} 处")
    for d, n in sorted(per_dir.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {d}: {n} 处")
    if not args.dry_run and total:
        print("\n下一步：")
        print("  python tools/build_static_from_m.py . zh_Hans")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
