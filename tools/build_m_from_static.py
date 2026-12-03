#!/usr/bin/env python3
"""Derive an m_* table tree from a static/<lang>.json bundle.

static/<lang>.json is {table: {subkey: {ja: zh}}}; the m_* layout the
s88037zz/AbyssMod build reads is one flat {ja: zh} file per table at
translations/m_<table>/<lang>.json.  Generating the m_* tree makes a repo work
with both mod lineages.

Usage: python build_m_from_static.py <repo-root> <lang>
"""
import json
import sys
from collections import Counter
from pathlib import Path

root, lang = Path(sys.argv[1]), sys.argv[2]
trans = root / "translations"
src = trans / "static" / f"{lang}.json"
if not src.is_file():
    raise SystemExit(f"missing {src}")

bundle = json.loads(src.read_text(encoding="utf-8-sig"))
written = 0
total = 0
for table, sub in bundle.items():
    if not isinstance(sub, dict):
        continue
    counts = Counter()
    for subkey, pairs in sub.items():
        if isinstance(pairs, dict):
            for ja, zh in pairs.items():
                if isinstance(zh, str) and zh.strip():
                    counts[(ja, zh)] += 1
        elif isinstance(pairs, str) and pairs.strip():
            counts[(subkey, pairs)] += 1
    flat = {}
    for (ja, zh), _n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0])):
        flat.setdefault(ja, zh)
    if not flat:
        continue
    out = trans / table / f"{lang}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(json.dumps(flat, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    written += 1
    total += len(flat)
print(f"wrote {written} m_* tables, {total} flat entries from {src.name}")
