#!/usr/bin/env python3
"""Keep a few short UI labels at their original width.

Some labels are drawn inside a box measured for the Japanese string, and the
game lets Unity wrap the text when it no longer fits. "Lv" is about 1 em;
"等级" is 2 em, so the label breaks into two lines ("等" / "级") and the same
row is left too little room for a three digit level, which then wraps as well.
Longer strings are not affected: "羁绊Lv" / "同步Lv" already contain Latin and
sit in wide banners.

So a handful of keys stay untranslated on purpose. The rule is mechanical:
value = key. Wording is otherwise free.

    python tools/ui_fit.py --root .             # apply the rules
    python tools/ui_fit.py --root . --check     # CI guard, exit 1 on drift
    python tools/ui_fit.py --root . --report    # list other width suspects

`--report` never writes. It is a review aid for the same class of bug, not a
rule: most flagged strings sit in generously sized boxes and are fine.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

# section dir (under translations/) -> keys that must keep the original text.
KEEP_ORIGINAL: dict[str, set[str]] = {
    # Party/edit screens: the label box fits "Lv"; "等级" wraps to two lines.
    "ui_texts": {"Lv"},
}

SKIP_DIRS = {"manifest", "replacements", "m_ng_words", "novels_evs_all",
             "novels_hmn_all", "novels_hmr_all", "novels_mas_all",
             "novels_men_all", "static", "novels"}


def em_width(text: str) -> float:
    """Rough advance width of a string in em units."""
    total = 0.0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 1.0
        elif ch in "il.,:;'!|":
            total += 0.28
        else:
            total += 0.52
    return total


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def load(path: Path):
    try:
        return json.loads(path.read_bytes().decode("utf-8-sig"))
    except (json.JSONDecodeError, OSError):
        return None


def apply_rules(trans: Path, lang: str, write: bool) -> int:
    changed = 0
    for section, keys in sorted(KEEP_ORIGINAL.items()):
        path = trans / section / f"{lang}.json"
        if not path.is_file():
            continue
        data = load(path)
        if not isinstance(data, dict):
            continue
        touched = False
        for key in sorted(keys):
            if key in data and data[key] != key:
                if write:
                    data[key] = key
                touched = True
                changed += 1
        if touched and write:
            dump(path, data)
    return changed


def check_rules(trans: Path, lang: str) -> list[str]:
    bad: list[str] = []
    for section, keys in sorted(KEEP_ORIGINAL.items()):
        path = trans / section / f"{lang}.json"
        data = load(path)
        if not isinstance(data, dict):
            continue
        for key in sorted(keys):
            if key in data and data[key] != key:
                bad.append(f"{section}: {key!r} -> {data[key]!r}")
    return bad


def report(trans: Path, lang: str) -> int:
    rows: list[tuple[float, str, str, str, float, float]] = []
    for path in sorted(trans.rglob(f"{lang}.json")):
        rel = path.relative_to(trans)
        if rel.parts[0] in SKIP_DIRS:
            continue
        data = load(path)
        if not isinstance(data, dict):
            continue
        for key, value in data.items():
            if not isinstance(value, str):
                continue
            if len(key) > 8 or len(value) > 8:
                continue
            if "{0}" in key or "<" in key or "\n" in key or "\\n" in key:
                continue
            ke, ve = em_width(key), em_width(value)
            if ve >= 1.9 and ve / max(ke, 0.1) >= 1.7:
                rows.append((ve / max(ke, 0.1), rel.parts[0], key, value, ke, ve))
    rows.sort(key=lambda r: -r[0])
    print(f"疑似超宽 {len(rows)} 条（仅提示，不自动改）：")
    for ratio, section, key, value, ke, ve in rows:
        print(f"  {section:22s} {key!r:12s} -> {value!r:12s} "
              f"{ke:.2f}em -> {ve:.2f}em  x{ratio:.2f}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    if args.report:
        return report(trans, args.lang)

    if args.check:
        bad = check_rules(trans, args.lang)
        if bad:
            print(f"宽度保护被改动 {len(bad)} 条：")
            for line in bad:
                print("  " + line)
            print("运行 python tools/ui_fit.py --root . 修复。")
            return 1
        print("宽度保护：通过")
        return 0

    changed = apply_rules(trans, args.lang, write=True)
    print(f"宽度保护：保留原文 {changed} 条")
    if changed:
        print("\n下一步：")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
