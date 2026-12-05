#!/usr/bin/env python3
"""Turn the mod's collector dump into usable ui_texts rows.

Some dialogs are not a fixed line: the game formats a Japanese sentence with a
title it has already translated, e.g.

    「埃尔多拉纳第一舞者！」<br>を再生します。よろしいですか？

The mod matches whole strings, so a `{0}` template never fires on that. The
mod's collector (`Collector/CollectText`, on by default) writes every such
unmatched string to `BepInEx/plugins/AbyssMod/dump/*_raw.json`. This tool
rewrites the Japanese half of each string whose *shape* is known, keeps the
translated part untouched, and merges the result into `ui_texts`.

Unknown shapes are printed so they can be translated by hand; nothing is
invented. Existing keys are never overwritten.

Usage:
    python tools/absorb_dump.py --root . --dump "<game>/BepInEx/plugins/AbyssMod/dump"
    python tools/absorb_dump.py --root . --dump ... --dry-run
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# (pattern on the collected line, replacement) -- the captured groups are the
# parts the game already translated, so they must survive verbatim.
SHAPES: list[tuple[re.Pattern[str], str]] = [
    # 好感剧情 / CG 播放确认
    (re.compile(r"^「(.+?)」<br>を再生します。よろしいですか？$"),
     r"「\1」<br>要播放吗？"),
    (re.compile(r"^「(.+?)」\\nを再生します、よろしいですか？$"),
     r"「\1」\\n要播放吗？"),
    (re.compile(r"^「(.+?)」<br>を再生しますか？$"),
     r"「\1」<br>要播放吗？"),
    (re.compile(r"^(.+?)\\nを再生しますか？$"),
     r"\1\\n要播放吗？"),
    (re.compile(r"^(.+?)\\nを入手$"),
     r"\1\\n已获得"),
    # 结算画面：房间名已译好，后面跟一个日文后缀
    (re.compile(r"^(.+)の満足度$"), r"\1的满意度"),
    (re.compile(r"^(.+)の満足度（(.+)）$"), r"\1的满意度（\2）"),
    # 活动开放日期
    (re.compile(r"^([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日([0-9]{1,2}:[0-9]{2})に解放$"),
     r"\1年\2月\3日\4 解放"),
    # 抽卡确认框：费用 / 卡池名 / 次数，三段都可能被替换过
    (re.compile(r"^<color=#4CF37B>(.+?)</color>を消費して\\n<color=#4CF37B>(.+?)</color>を"
                r"<color=#4CF37B>(.+?)</color>実行しますか？$"),
     r"要消耗<color=#4CF37B>\1</color>\\n抽取<color=#4CF37B>\2</color>"
     r"<color=#4CF37B>\3</color>吗？"),
    # 游戏掉落日志：稀有度前缀 + 已译好的道具名
    (re.compile(r"^ランク([0-9]+)のコモン (.+)$"), r"Rank\1 普通 \2"),
    (re.compile(r"^ランク([0-9]+)のエピック (.+)$"), r"Rank\1 史诗 \2"),
    (re.compile(r"^ランク([0-9]+)のレジェンダリー (.+)$"), r"Rank\1 传说 \2"),
    # 交流：能力解放 / 能力上限
    (re.compile(r"^「(.+?)」の新しいアビリティ<br><color=#4cf37b>「(.+?)」</color>を解放可能になりました。$"),
     r"「\1」的新能力<br><color=#4cf37b>「\2」</color>已可解锁。"),
    (re.compile(r"^「(.+?)」の最大Lvが([0-9]+)に上昇！$"),
     r"「\1」的最大Lv提升至\2！"),
    # 员工登记
    (re.compile(r"^(.+?)はスタッフとしておしごとできるようになりました$"),
     r"\1可以作为员工工作了"),
    (re.compile(r"^スタッフとして<br>【(.+?)】を登録しました。$"),
     r"已将【\1】登记为员工。"),
]

# Exact strings whose shape carries no reusable part. Keep each one short.
MANUAL: dict[str, str] = {
    "カノンコール": "加农呼唤",
    "<color=#4CF37B>アビスジェムx3000</color>を消費して\\n"
    "<color=#4CF37B>阿尔巴精选卡池</color>を<color=#4CF37B>10回</color>実行しますか？":
        "要消耗<color=#4CF37B>深渊宝石x3000</color>\\n"
        "抽取<color=#4CF37B>阿尔巴精选卡池</color><color=#4CF37B>10回</color>吗？",    "ボス挑戦券を消費して ステージをスキップします。": "消耗首领挑战券跳过该关卡。",
    # 模拟战 / 镜影 的关卡名：日文角色名 + 等级
    "アルバ Lv80": "阿尔巴 Lv80",
    "シュリ模擬戦 Lv20": "朱里模拟战 Lv20",
    "シュリ模擬戦 Lv40": "朱里模拟战 Lv40",
    "シュリ模擬戦 Lv55": "朱里模拟战 Lv55",
    "シュリ模擬戦 Lv20をクリアで開放": "通关朱里模拟战 Lv20 后解锁",
    "「シュリ模擬戦 Lv40」が解放されました": "「朱里模拟战 Lv40」已解锁",
    "アルバ模擬戦 Lv50": "阿尔巴模拟战 Lv50",
    "アルバ＆シュリ Lv50": "阿尔巴＆朱里 Lv50",
    "アルバ＆シュリ Lv80": "阿尔巴＆朱里 Lv80",
    "鏡影のドリームチーム Lv100": "镜影梦之队 Lv100",
    "鏡影のドリームチーム Lv110": "镜影梦之队 Lv110",
    # 蕾西亚的个人介绍（标题类文本，换行位置与原文一致）
    "ミレスガルド国王の娘で、若くして\nミレスガルド騎士団の騎士団長を務める。\n"
    "その剣の腕は、現ミレスガルド騎士団内\nでは最強と言われている。\n"
    "また、知力も高く、ミレスガルドの代表\nとして他国との外交役も担う。\n"
    "その美しい見た目とカリスマ性で彼女の\nファンは多い。性格は生真面目でクール。\n"
    "一部の部下たちには堅物扱いされている。\n"
    "三大国会議で、英雄の血を持つ主人公を\n前線基地の司令官に任命することを\n推薦した人物の一人。":
        "米雷斯加德国王之女，年纪轻轻便\n担任米雷斯加德骑士团的团长。\n"
        "其剑术在现米雷斯加德骑士团内\n被公认为最强。\n"
        "同时才智出众，作为米雷斯加德的代表\n也负责与他国的外交事务。\n"
        "凭借美貌与人格魅力，她\n拥有众多追随者。性格认真而冷静。\n"
        "部分部下视她为不懂变通之人。\n"
        "在三大国会议上，她正是推荐\n将拥有英雄之血的主人公\n"
        "任命为前线基地司令官的人物之一。",
    # 深渊代码名：本身就是繁体中文，转简体即可
    "致命脈衝・改": "致命脉冲・改",    "護殼防禦・改": "护壳防御・改",
    "堅固護甲・改": "坚固护甲・改",
    "加壓者・改": "加压者・改",
    "堅硬軀體・改": "坚硬躯体・改",
    "超載擊發・真": "超载击发・真",
    "共鳴核心・真": "共鸣核心・真",
    "爆破機動・真": "爆破机动・真",
    "深淵破壞者・真": "深渊破坏者・真",
    "疾風之波・改": "疾风之波・改",
    "音速突襲・改": "音速突袭・改",
    "背襲打擊・改": "背袭打击・改",
}

# Developer placeholders the game itself draws (test text, dummy names).
JUNK = [    "あいうえお", "本文の入力", "一二三四五六七八九十", "プロフィール250文字",
    "ダミーのテキスト", "見出し", "〇〇", "特殊スキル名", "アビスコード名",
    "ストーリー名", "施設の建設", "アップグレードツリー名", "特定アップグレードツリー",
    "飢餓効果を付与された味方が「飢",
]


def is_junk(text: str) -> bool:
    return any(marker in text for marker in JUNK)


KANA = re.compile(r"[\u3040-\u30ff]")


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--dump", type=Path, required=True, help="directory holding *_raw.json")
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    ui_path = trans / "ui_texts" / f"{args.lang}.json"
    if not ui_path.is_file():
        raise SystemExit(f"missing {ui_path}")
    if not args.dump.is_dir():
        raise SystemExit(f"dump directory not found: {args.dump}")

    ui = json.loads(ui_path.read_bytes().decode("utf-8-sig"))
    # A string already covered by any table never shows up as Japanese, so only
    # ui_texts is a write target; the rest just suppress false "missing" reports.
    covered = set(ui)
    for section in ("names", "titles", "descriptions", "ability_descriptions",
                    "m_ability_details"):
        other = trans / section / f"{args.lang}.json"
        if other.is_file():
            covered |= set(json.loads(other.read_bytes().decode("utf-8-sig")))
    added: list[tuple[str, str]] = []
    unknown: list[tuple[str, str]] = []
    skipped = 0

    for path in sorted(args.dump.glob("*_raw.json")):
        category = path.name[: -len("_raw.json")]
        collected = json.loads(path.read_bytes().decode("utf-8-sig"))
        for text in collected:
            if not isinstance(text, str) or not text.strip():
                continue
            if text in covered:
                continue
            if is_junk(text):
                skipped += 1
                continue
            manual = MANUAL.get(text)
            if manual is not None:
                added.append((text, manual))
                if not args.dry_run:
                    ui[text] = manual
                continue
            done = False
            for pattern, repl in SHAPES:
                if pattern.match(text):
                    value = pattern.sub(repl, text)
                    # A captured group may itself still be Japanese (the game
                    # renders some parts from an untranslated table). Refuse
                    # such a half-translated result instead of shipping it.
                    if value != text and not KANA.search(value):
                        added.append((text, value))
                        if not args.dry_run:
                            ui[text] = value
                        done = True
                    break
            if not done:
                unknown.append((category, text))

    print(f"按形状补译 {len(added)} 条" + ("（dry-run，未写入）" if args.dry_run else ""))
    for key, value in added:
        print(f"  {key!r}")
        print(f"    -> {value!r}")
    if skipped:
        print(f"跳过开发占位串 {skipped} 条")
    if unknown:
        print(f"\n形状未知 {len(unknown)} 条，需要人工翻：")
        for category, text in unknown[:40]:
            print(f"  [{category}] {text!r}")
        if len(unknown) > 40:
            print(f"  … 另 {len(unknown) - 40} 条")
    if added and not args.dry_run:
        dump(ui_path, ui)
        print("\n下一步：")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
