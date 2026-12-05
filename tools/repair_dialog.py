#!/usr/bin/env python3
"""Repair two data faults found in play.

1. m_novel_characters carries a `title` column (short story titles) and a
   `description` column (the summary under it). Eight rows had the summary
   pasted onto the title key, so the 交流 unlock popup drew a 69-character
   paragraph inside a box sized for one short line. b294 keeps both columns
   apart, so its `title` field is the authority here.

2. Ability descriptions use `{13.7% / 15秒}` to mark the number the game
   colours. Some rows moved the closing brace to the end of the bracket, which
   leaves `{` open: the formatter then prints the number uncoloured and shows
   the brace as a stray glyph.

Run with --dry-run first.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

B294 = Path(r"G:\Users\DAI ZHIWEI\Documents\deepseek-harness\DotAbyssX Quest\repos\translation\translations")

# `【{13.7% / 15秒】` -> `【{13.7%} / 15秒】`; also the plain `{13.7% / 15秒】` case.
OPEN_PERCENT = re.compile(r"\{(\d+(?:\.\d+)?%)\s*/\s*([^}】]*)】")
# `【{[SLOT]秒】` -> `【{[SLOT]秒}】`: a slot lost its closing brace.
OPEN_SLOT = re.compile(r"(\{\[[^\]]+\][^}】{]*?)】")


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def fix_braces(value: str) -> tuple[str, bool]:
    """Close each `{number%` group right after the number."""
    new, n = OPEN_PERCENT.subn(r"{\1} / \2】", value)
    if new.count("{") < new.count("}"):
        return new, n > 0
    # A `{[SLOT]…】` that never closed: put the brace back before the bracket.
    fixed, m = OPEN_SLOT.subn(r"\1}】", new)
    if m and fixed.count("{") == fixed.count("}"):
        return fixed, True
    return new, n > 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    # --- 1. character titles polluted with their summaries -------------------
    titles = json.loads((B294 / "static" / f"{args.lang}.json")
                        .read_bytes().decode("utf-8"))["m_novel_characters"]["title"]
    nc_path = trans / "m_novel_characters" / f"{args.lang}.json"
    rows = json.loads(nc_path.read_bytes().decode("utf-8"))
    fixed_rows = []
    for key, value in list(rows.items()):
        want = titles.get(key)
        if want is None or value == want:
            continue
        if len(value) > 2 * max(len(want), 4):
            fixed_rows.append((key, value, want))
            rows[key] = want
    if fixed_rows and not args.dry_run:
        dump(nc_path, rows)
    print(f"标题/简介错位: 修 {len(fixed_rows)} 条")
    for key, old, new in fixed_rows:
        print(f"  {key!r}")
        print(f"    - {old[:48]}…" if len(old) > 48 else f"    - {old}")
        print(f"    + {new}")

    # --- 2. unclosed {number% groups ----------------------------------------
    brace_files = 0
    brace_rows = 0
    for path in sorted(trans.rglob(f"{args.lang}.json")):
        rel = path.relative_to(trans)
        if rel.parts[0] in {"manifest", "replacements", "m_ng_words"}:
            continue
        obj = json.loads(path.read_bytes().decode("utf-8"))
        changed = False

        def fix_flat(flat: dict) -> bool:
            hit = False
            for key, value in flat.items():
                if not isinstance(value, str):
                    continue
                new, did = fix_braces(value)
                if did:
                    flat[key] = new
                    hit = True
            return hit

        if rel.parts[0] == "static":
            for fields in obj.values():
                if not isinstance(fields, dict):
                    continue
                for sub in fields.values():
                    if isinstance(sub, dict) and fix_flat(sub):
                        changed = True
        else:
            changed = fix_flat(obj)
        if changed:
            brace_files += 1
            if not args.dry_run:
                dump(path, obj)
    print(f"\n花括号位置: 修 {brace_files} 个文件")

    if not args.dry_run:
        print("\n下一步：")
        print("  python tools/build_static_from_m.py . zh_Hans")
        print("  python tools/build_manifest.py --root .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
