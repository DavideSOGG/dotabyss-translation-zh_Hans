#!/usr/bin/env python3
"""Flatten a nested ui_texts file into the flat {日文: 中文} map the plugin reads.

AbyssMod looks UI text up with table.TryGetValue(displayedText), and its loader
deserializes Dictionary<string, string>; a nested {path: {ja: zh}} file fails to
parse and the whole ui_texts table is dropped.

Usage: python flatten_ui_texts.py <repo-root> <lang>
"""
import json
import sys
from collections import Counter
from pathlib import Path

root, lang = Path(sys.argv[1]), sys.argv[2]
path = root / "translations" / "ui_texts" / f"{lang}.json"
if not path.is_file():
    raise SystemExit(f"missing {path}")

data = json.loads(path.read_text(encoding="utf-8-sig"))
if all(isinstance(v, str) for v in data.values()):
    print(f"{path}: already flat ({len(data)} entries), nothing to do")
    raise SystemExit(0)

counts = Counter()
for _key, sub in data.items():
    if isinstance(sub, dict):
        for ja, zh in sub.items():
            if isinstance(zh, str) and zh.strip():
                counts[(ja, zh)] += 1

best = {}
for (ja, zh), n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1])):
    best.setdefault(ja, zh)

conflicts = {}
for (ja, zh) in counts:
    conflicts.setdefault(ja, set()).add(zh)
dup = sum(1 for v in conflicts.values() if len(v) > 1)

payload = json.dumps(best, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
path.write_bytes(payload)
print(f"flattened: {len(data)} paths -> {len(best)} flat entries "
      f"({dup} source strings had conflicting translations, kept the most frequent)")
print(f"wrote {path} ({len(payload)} bytes)")
