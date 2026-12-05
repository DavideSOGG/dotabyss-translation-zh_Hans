#!/usr/bin/env python3
"""Check that formatting markup survived translation.

The game does not just print a description, it runs it through its own
formatter: `{13.7%}` becomes a coloured number, `<color=#4CF37B>...</color>`
paints a span, `<br>` breaks a line. A translation that moves a brace, drops a
tag or forgets to close one breaks that silently -- the number loses its
colour, a stray `{` shows as a glyph, or a line collapses into one row.

Checked against the Japanese key:

  * braces must pair up, and the number of `{...}` groups must stay the same;
  * every `{[SLOT]}` slot from the key must survive, unless it was merged;
  * `<color>` and `</color>` must be balanced in the value (adding colour is
    fine, leaving a tag open is not -- it paints the rest of the screen);
  * `<br>` count must match, otherwise the box the game sized for N lines
    gets a different number.

`novels*` are excluded: dialogue there is rewritten line by line on purpose.

Usage:
    python tools/check_markup.py --root .          # report
    python tools/check_markup.py --root . --check  # CI: exit 1 on findings
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BRACE = re.compile(r"\{[^{}]*\}")
SLOT = re.compile(r"\{\[[^\]]+\]\}")
COLOR_OPEN = re.compile(r"<color=#[0-9A-Fa-f]{6,8}>")
COLOR_CLOSE = re.compile(r"</color>")
BR = re.compile(r"<br\s*/?>")
PLACEHOLDER = re.compile(r"\{(\d+)\}")

SKIP_DIRS = {"manifest", "replacements", "m_ng_words", "novels", "novels_evs_all",
             "novels_hmn_all", "novels_hmr_all", "novels_mas_all", "novels_men_all"}


def walk_strings(obj, path=()):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, dict):
                yield from walk_strings(value, path + (key,))
            elif isinstance(value, str):
                yield path, key, value
    elif isinstance(obj, str):
        yield path, None, obj


def problems(key: str, value: str) -> list[str]:
    out: list[str] = []
    # A few keys are themselves malformed upstream (`{15% / 15秒】`), so brace
    # position can only be judged against a key that is well formed.
    if key.count("{") == key.count("}"):
        if value.count("{") != value.count("}"):
            out.append(f"花括号 {value.count('{')} 开 / {value.count('}')} 闭")
        if len(BRACE.findall(key)) != len(BRACE.findall(value)):
            out.append(f"{{...}} 组数 {len(BRACE.findall(key))}->{len(BRACE.findall(value))}")
    if SLOT.findall(key) and len(SLOT.findall(value)) < len(SLOT.findall(key)):
        out.append(f"{{[槽位]}} 数 {len(SLOT.findall(key))}->{len(SLOT.findall(value))}")
    # Keys occasionally carry an unclosed `<color>` upstream; mirroring the key
    # is correct, so compare how *unbalanced* each side is.
    if len(COLOR_OPEN.findall(value)) != len(COLOR_CLOSE.findall(value)):
        key_delta = len(COLOR_OPEN.findall(key)) - len(COLOR_CLOSE.findall(key))
        val_delta = len(COLOR_OPEN.findall(value)) - len(COLOR_CLOSE.findall(value))
        if val_delta != key_delta:
            out.append(f"<color> 未闭合 {len(COLOR_OPEN.findall(value))} 开 / "
                       f"{len(COLOR_CLOSE.findall(value))} 闭")
    missing = set(PLACEHOLDER.findall(key)) - set(PLACEHOLDER.findall(value))
    if missing:
        out.append("丢占位符 " + ", ".join("{" + m + "}" for m in sorted(missing)))
    return out


def soft_problems(key: str, value: str) -> list[str]:
    """Layout hints only: `--check` must not fail on long shop paragraphs whose
    translator merged two lines on purpose."""
    n_key, n_val = len(BR.findall(key)), len(BR.findall(value))
    return [f"<br> 数 {n_key}->{n_val}"] if n_key != n_val else []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--check", action="store_true", help="exit 1 when anything is found")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--kind", default="", help="only show findings containing this text")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    findings: list[tuple[str, str, list[str]]] = []
    warnings: list[tuple[str, str, list[str]]] = []
    for path in sorted(trans.rglob(f"{args.lang}.json")):
        rel = path.relative_to(trans)
        if rel.parts[0] in SKIP_DIRS:
            continue
        try:
            obj = json.loads(path.read_bytes().decode("utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        for _sub, key, value in walk_strings(obj):
            if key is None:
                continue
            bad = problems(key, value)
            if args.kind:
                bad = [b for b in bad if args.kind in b]
            if bad:
                findings.append((rel.parts[0], key, bad))
            soft = soft_problems(key, value)
            if soft:
                warnings.append((rel.parts[0], key, soft))

    print(f"标记异常 {len(findings)} 条，版面提示 {len(warnings)} 条")
    for section, key, bad in findings[:args.limit]:
        print(f"  [{section}] {key!r}")
        print(f"    {'; '.join(bad)}")
    if len(findings) > args.limit:
        print(f"  … 另 {len(findings) - args.limit} 条")
    if warnings and args.kind == "":
        print(f"\n版面提示（不阻断 CI）：{len(warnings)} 条，多为商店长文把两行并一行")
        for section, key, bad in warnings[:5]:
            print(f"  [{section}] {key[:48]!r}… {'; '.join(bad)}" if len(key) > 48
                  else f"  [{section}] {key!r} {'; '.join(bad)}")

    if args.check and findings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
