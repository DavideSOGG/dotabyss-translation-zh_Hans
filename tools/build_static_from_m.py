#!/usr/bin/env python3
"""Build translations/static/<lang>.json from a client-version m_* table tree.

The m_* directories hold flat {"日文": "中文"} maps per table; AbyssStaticFix
reads one bundle shaped {table: {subkey: {"日文": "中文"}}} and flattens it.
"""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
lang = sys.argv[2]
trans = root / "translations"

bundle = {}
for d in sorted(trans.glob("m_*")):
    if not d.is_dir():
        continue
    f = d / f"{lang}.json"
    if not f.is_file():
        continue
    data = json.loads(f.read_text(encoding="utf-8-sig"))
    if not data:
        continue
    if all(isinstance(v, dict) for v in data.values()):
        bundle[d.name] = data
    else:
        bundle[d.name] = {"all": {k: v for k, v in data.items() if isinstance(v, str) and v}}

out = trans / "static" / f"{lang}.json"
out.parent.mkdir(parents=True, exist_ok=True)
payload = json.dumps(bundle, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
out.write_bytes(payload)
print(f"static: {len(bundle)} tables, {len(payload)/1048576:.1f} MiB -> {out}")
