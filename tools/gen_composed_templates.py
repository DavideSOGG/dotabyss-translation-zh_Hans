#!/usr/bin/env python3
"""Cover the composed dialogs whose only variable is a number or a known name.

The game builds some popups by formatting a Japanese sentence with a part it
has already translated, e.g.

    「诺瓦露的鼓舞」の最大Lvが10に上昇！

The mod matches whole strings, but its template matcher normalises numbers:
the live line turns into a key with `{0}`, `{1}`, ... wherever digits were.
So one key per already-translated part covers every number that part can take:

    「诺瓦露的鼓舞」の最大Lvが{0}に上昇！

The ability names come from `m_character_abilities`, which the mod patches in
place, so the game prints the Chinese name and the Japanese half is fixed.
Generating one row per ability means a new rerelease does not need a fresh
dump round-trip.

Two playback-confirm dialogs work the same way, but their variable part is a
title / a name, not a number, so one row per known value is generated:

    「已翻译标题」<br>を再生します。よろしいですか？  ->  即将播放「已翻译标题」<br>是否继续？
    {角色名}\nを再生しますか？                        ->  要播放{角色名}吗？

Titles come from `m_novel_characters` (short values without markup are titles;
the table is flat, so the split from descriptions is a length heuristic
calibrated on the maintainer's field-structured dump: title <= 28 chars passes
100%, 96.7% of descriptions rejected — a few short descriptions become
harmless dead keys, never matching runtime). Names come from `names`.

The same pass also rewrites legacy/broken values of these dialog families to
the wording above (idempotent), e.g. `「X」<br>要播放吗？` and
`将播放「剧情名」<br>。确定吗？`.

Usage:
    python tools/gen_composed_templates.py --root .
    python tools/gen_composed_templates.py --root . --dry-run
    python tools/gen_composed_templates.py --root . --check
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# A generated key must never swallow a name that is still Japanese, or the row
# would ship a half-translated string that looks translated. Letters only:
# ・(U+30FB) 等日文标点不是假名，不能因此丢弃含「·/・」的名字。
KANA = re.compile(r"[\u3041-\u3096\u30A1-\u30FA]")

# Playback-confirm legacy value rewrites. Idempotent: the replacement text is
# not matched by any pattern again. 分离符跟随 key：<br> / \n / 字面量 \n。
LEGACY_REWRITES = [
    (re.compile(r"^「(.+)」<br>を再生します。よろしいですか？$"),
     lambda m: f"即将播放「{m.group(1)}」<br>是否继续？"),
    (re.compile(r"^「(.+)」\nを再生します、よろしいですか？$"),
     lambda m: f"即将播放「{m.group(1)}」\n是否继续？"),
    (re.compile(r"^「(.+)」\\nを再生します、よろしいですか？$"),
     lambda m: f"即将播放「{m.group(1)}」\\n是否继续？"),
    (re.compile(r"^(.+?)\nを再生しますか？$"),
     lambda m: f"要播放{m.group(1)}吗？"),
    (re.compile(r"^(.+?)\\nを再生しますか？$"),
     lambda m: f"要播放{m.group(1)}吗？"),
]


def load(path: Path) -> dict[str, str]:
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def usable(value: str, max_len: int | None = None) -> bool:
    """A value that may enter a composed key: no kana, no braces, no markup."""
    if not value or not isinstance(value, str):
        return False
    if KANA.search(value) or "{" in value or "}" in value or "<" in value:
        return False
    if "\n" in value or "占位" in value:
        return False
    if max_len is not None and len(value) > max_len:
        return False
    return True


def families(root: Path, lang: str) -> list[tuple[str, str]]:
    """(normalised key, value) pairs, one per already-translated variable part."""
    out: list[tuple[str, str]] = []

    abilities = root / "translations" / "m_character_abilities" / f"{lang}.json"
    if abilities.is_file():
        names = {v for v in load(abilities).values() if v}
        for name in sorted(names):
            if KANA.search(name) or "{" in name or "}" in name:
                continue
            out.append((
                f"「{name}」の最大Lvが{{0}}に上昇！",
                f"「{name}」的最大Lv提升至{{0}}！",
            ))

    # 活动 / 支线的开放时间：年月日与时分都可能变，一个键覆盖全部。
    out.append(("{0}年{1}月{2}日{3}:{4}に解放", "{0}年{1}月{2}日{3}:{4}解锁"))

    # 活动期间：2026/12/07 ～ 2026/12/13 04:59まで
    out.append(("{0}/{1}/{2} ～ {3}/{4}/{5} {6}:{7}まで",
                "{0}/{1}/{2} ～ {3}/{4}/{5} {6}:{7}截止"))

    # 灾厄战出击确认：Boss 名是打表改好的中文，日文只剩句尾
    bosses = root / "translations" / "m_disaster_bosses" / f"{lang}.json"
    if bosses.is_file():
        for cn in sorted(set(load(bosses).values())):
            if KANA.search(cn) or "{" in cn or "}" in cn:
                continue
            out.append((f"{cn}に出撃します。", f"向{cn}出击。"))

    # 播放确认弹窗 · 标题族（\n 换行形态）：运行期是「标题」+换行+问句。
    # 游戏同时存在 <br>を再生します。よろしいですか？ 与 \nを再生しますか？ 两种
    # 日文框架（实测同一个角色列表里混用，2026-12-14 验收截图 120/121/122），
    # 译文必须统一成与 <br> 形态相同的措辞，否则同一屏出现两种句式。
    # 字面量 \\n 变体一并收录（值保留同一分隔符形态）。
    out.append(("「{0}」\nを再生しますか？", "即将播放「{0}」\n是否继续？"))
    out.append(("「{0}」\\nを再生しますか？", "即将播放「{0}」\\n是否继续？"))

    # 播放确认弹窗 · 标题族：游戏把已译标题包进「」再拼日文框架
    novel_chars = root / "translations" / "m_novel_characters" / f"{lang}.json"
    if novel_chars.is_file():
        titles = {v for v in load(novel_chars).values() if usable(v, max_len=28)}
        for t in sorted(titles):
            out.append((f"「{t}」<br>を再生します。よろしいですか？",
                        f"即将播放「{t}」<br>是否继续？"))

    # 播放确认弹窗 · 名字族：第一行是角色名，第二行是日文问句
    names_path = root / "translations" / "names" / f"{lang}.json"
    if names_path.is_file():
        for n in sorted({v for v in load(names_path).values() if usable(v)}):
            out.append((f"{n}\nを再生しますか？", f"要播放{n}吗？"))
    return out


def fix_legacy(ui: dict) -> int:
    """Rewrite legacy/broken playback-confirm values; returns rewrites."""
    fixed = 0
    for key, value in list(ui.items()):
        if not isinstance(value, str):
            continue
        for pattern, repl in LEGACY_REWRITES:
            m = pattern.fullmatch(key)
            if m:
                new = repl(m)
                if value != new:
                    ui[key] = new
                    fixed += 1
                break
    return fixed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="只报告缺失的行，不写文件；有缺失时以 1 退出")
    args = ap.parse_args()

    root = args.root.resolve()
    ui_path = root / "translations" / "ui_texts" / f"{args.lang}.json"
    if not ui_path.is_file():
        raise SystemExit(f"missing {ui_path}")
    ui = load(ui_path)

    fixed = fix_legacy(ui)

    added: list[tuple[str, str]] = []
    conflicts: list[tuple[str, str, str]] = []
    for key, value in families(root, args.lang):
        old = ui.get(key)
        if old is None:
            added.append((key, value))
            ui[key] = value
        elif old != value:
            conflicts.append((key, old, value))

    print(f"按编号生成的组合模板 {len(added)} 条"
          + ("（dry-run，未写入）" if args.dry_run or args.check else ""))
    for key, value in added[:5]:
        print(f"  {key!r}")
        print(f"    -> {value!r}")
    if len(added) > 5:
        print(f"  … 另 {len(added) - 5} 条")
    if conflicts:
        print(f"\n已有同键但译文不同 {len(conflicts)} 条（保留现有译文）：")
        for key, old, new in conflicts:
            print(f"  {key!r}\n    现有 {old!r}\n    生成 {new!r}")
    print(f"\n旧译文统一改写 {fixed} 条"
          + ("（dry-run，未写入）" if args.dry_run or args.check else ""))

    if args.check:
        return 1 if added else 0
    if (added or fixed) and not args.dry_run:
        dump(ui_path, ui)
        print("\n下一步：")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())

