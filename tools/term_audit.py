#!/usr/bin/env python3
"""Keep one wording per concept.

Several upstreams translated the same Japanese term differently, and the mix
showed up on one screen (满足度 / 满意度 side by side, 转蛋 / 扭蛋 / 抽卡 in the
same banner). `fix_vocab.WORDS` now rewrites the variants, so this tool exists
to prove that it stayed complete: any variant turning up again means either an
upstream brought back an old spelling or a hand edit slipped in.

`--check` is what the sync workflow runs. `--report` just prints the numbers.

Usage:
    python tools/term_audit.py --root .            # report
    python tools/term_audit.py --root . --check    # fail on any variant
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# canonical -> spellings that must not appear any more
PINNED: dict[str, tuple[str, ...]] = {
    "满意度": ("满足度",),
    "员工": ("工作人员", "职员"),
    "抽卡": ("转蛋", "扭蛋"),
}

SKIP_DIRS = {"manifest", "replacements", "m_ng_words"}


def walk_strings(obj):
    if isinstance(obj, dict):
        for value in obj.values():
            if isinstance(value, dict):
                yield from walk_strings(value)
            elif isinstance(value, str):
                yield value
    elif isinstance(obj, str):
        yield obj


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    hits: dict[str, list[tuple[str, str]]] = {v: [] for variants in PINNED.values()
                                              for v in variants}
    canonical_counts: dict[str, int] = {c: 0 for c in PINNED}

    for path in sorted(trans.rglob(f"{args.lang}.json")):
        rel = path.relative_to(trans)
        if rel.parts[0] in SKIP_DIRS:
            continue
        try:
            obj = json.loads(path.read_bytes().decode("utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        for value in walk_strings(obj):
            for canonical in PINNED:
                canonical_counts[canonical] += value.count(canonical)
            for variants in PINNED.values():
                for variant in variants:
                    if variant in value:
                        hits[variant].append((rel.parts[0], value[:60]))

    print("术语统计：")
    for canonical, variants in PINNED.items():
        states = "  ".join(f"{v}={len(hits[v])}" for v in variants)
        print(f"  {canonical}: {canonical_counts[canonical]} 处   {states}")

    bad = [(v, rows) for v, rows in hits.items() if rows]
    if bad:
        print(f"\n仍有旧写法 {sum(len(r) for _, r in bad)} 处：")
        for variant, rows in bad:
            for section, text in rows[:args.limit]:
                print(f"  [{section}] {variant} … {text!r}")
    if args.check and bad:
        print("\n运行 python tools/fix_vocab.py --root . 统一。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
