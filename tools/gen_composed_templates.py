#!/usr/bin/env python3
"""Cover the composed dialogs whose only variable is a number.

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
dump round-trip. Shapes without a number (title + `を再生します。よろしいですか？`)
cannot be covered this way and stay with `tools/absorb_dump.py`.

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
# would ship a half-translated string that looks translated.
KANA = re.compile(r"[\u3040-\u30ff]")


def load(path: Path) -> dict[str, str]:
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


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
    return out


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

    if args.check:
        return 1 if added else 0
    if added and not args.dry_run:
        dump(ui_path, ui)
        print("\n下一步：")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
