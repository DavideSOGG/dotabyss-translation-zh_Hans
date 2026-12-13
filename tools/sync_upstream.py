#!/usr/bin/env python3
"""Sync this repo from the upstream translation repos.

Only additions are applied by default: an existing key in this repo always
wins, so local corrections are never clobbered. Use --overwrite to take the
upstream text when both sides have the same key.

After syncing, regenerate the generated files and publish:

    python tools/build_static_from_m.py . zh_Hans
    python tools/build_manifest.py --root .
    git add -A && git commit -m "sync: upstream" && git push

Usage:
    python tools/sync_upstream.py                # apply additions
    python tools/sync_upstream.py --dry-run      # report only
    python tools/sync_upstream.py --overwrite    # upstream wins on conflicts
    python tools/sync_upstream.py --only Blackchocola --no-tables

Sources may shape their data differently from this repo. Two adapters are
applied automatically:

  * ui_texts / names published as {path: {ja: zh}} (path-keyed, e.g. the
    Android mod repo) are flattened to the flat {ja: zh} this client reads;
    when several paths disagree on one string the most frequent one wins.
   * a static bundle published as {table: {field: {ja: zh}}} is flattened into
     the flat {ja: zh} m_* tables this repo treats as the masterdata source.

   The default policy is "local wins", but a few upstream fixes are better than
   what this repo carries for the same key (truncations, naming drift, factual
   wording errors). A source may list such keys under `prefer`: those entries
   override the local value whenever the key already exists, after the same
   `fixes` cleanup as the rest of that source. Add with care, after comparing
   both sides by hand; additions need no entry here, they flow in normally.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

LANG = "zh_Hans"
UA = {"User-Agent": "abyss-sync/1.0"}

SOURCES = [
    {
        "name": "b294",
        "base": "https://raw.githubusercontent.com/b2941582329-lab/dotabyss-translation/refs/heads/main/translations",
        "novels": True,
        "sections": ["ui_texts", "names"],
        "tables": False,
    },
    {
        "name": "Blackchocola",
        "base": "https://raw.githubusercontent.com/Blackchocola/dotabyss-translation-zh_Hans/refs/heads/main/translations",
        "novels": True,
        "sections": ["names", "titles", "descriptions", "ability_descriptions"],
        "tables": True,
    },
    {
        # Android mod repo. Its novels are per-story but merged lines (keys no
        # longer match the Japanese lines) and it adds no story this repo lacks,
        # so only names / ui_texts / masterdata are imported.
        "name": "ztztfdsf",
        "base": "https://raw.githubusercontent.com/ztztfdsf/dotabyss-x-mod/refs/heads/main/translations",
        "novels": False,
        "sections": ["names", "ui_texts"],
        "tables": False,
        "static_as_tables": True,
        # base text is a traditional-Chinese translation run through OpenCC t2s,
        # so a few Taiwan words survive the character conversion
        "fixes": {"机率": "概率", "透过": "通过", "登入": "登录"},
        # Reviewed 2026-12-13 against his fixes (commits 8bae335..e14811a):
        # - 折角のデート…: ours dropped the おめかし clause (true truncation)
        # - 天使の厄災を解析…: ours wrote 天之灾厄 while every other table of
        #   ours says 天使之灾厄; his text matches our own naming
        # - 氷河の厄災を解析…: ours mistranslated 護符 as 纹章
        "prefer": {
            "static": {
                "m_character_skins": {
                    "折角のデートなので、おめかしをと……\nいかがでしょうか、御主人様":
                        "难得约会，我想着要好好打扮一下……\n您觉得如何，主人？",
                },
                "m_accessories": {
                    "天使の厄災を解析して作られた護符\nその厄災に抵抗する力を秘めている。":
                        "通过解析天使之灾厄制成的护符\n蕴含着抵抗该灾厄的力量。",
                    "氷河の厄災を解析して作られた護符\nその厄災に抵抗する力を秘めている。":
                        "通过解析冰河之灾厄制成的护符\n蕴含着抵抗该灾厄的力量。",
                },
            },
        },
    },
]


def fetch(url: str, timeout: int = 60) -> bytes | None:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:  # noqa: BLE001
            pass
    return None


def get_json(url: str):
    data = fetch(url)
    if data is None:
        return None
    try:
        return json.loads(data.decode("utf-8-sig"))
    except json.JSONDecodeError:
        return None


def load_local(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {}


def dump(path: Path, obj) -> bool:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    if path.is_file() and path.read_bytes() == payload:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return True


def merge_dict(
    local: dict, remote: dict, overwrite: bool, fixes: dict[str, str] | None = None
) -> tuple[dict, int, int]:
    """Union of both sides; local wins unless overwrite.

    `fixes` rewrites upstream wording into mainland usage before merging, for
    sources whose base text is a traditional-Chinese translation converted to
    simplified (that conversion maps characters, not vocabulary).
    """
    merged = dict(local)
    added = updated = 0
    for key, value in remote.items():
        if not isinstance(value, str) or not value.strip():
            continue
        if fixes:
            for bad, good in fixes.items():
                if bad in value:
                    value = value.replace(bad, good)
        if key not in merged:
            merged[key] = value
            added += 1
        elif overwrite and merged[key] != value:
            merged[key] = value
            updated += 1
    return merged, added, updated


def apply_prefer(merged: dict, prefer: dict, fixes: dict[str, str] | None) -> int:
    """Curated upstream wins: `prefer` overrides local text on existing keys.

    Keys the local side does not carry are skipped here — they enter through
    the normal merge as additions.
    """
    overridden = 0
    for key, value in prefer.items():
        if key not in merged or not isinstance(value, str) or not value.strip():
            continue
        if fixes:
            for bad, good in fixes.items():
                if bad in value:
                    value = value.replace(bad, good)
        if merged[key] != value:
            merged[key] = value
            overridden += 1
    return overridden


def flatten_path_map(obj: dict) -> dict:
    """{path: {ja: zh}} -> {ja: zh}; the most frequent translation wins.

    The Android mod keys ui_texts by runtime node path (including wildcard and
    depth-expanded copies of the same string). This client only does
    text-to-text lookup, so the path is dropped and duplicates collapse.
    """
    votes: dict[str, dict[str, int]] = {}
    for sub in obj.values():
        if not isinstance(sub, dict):
            continue
        for ja, zh in sub.items():
            if isinstance(zh, str) and zh.strip():
                bucket = votes.setdefault(ja, {})
                bucket[zh] = bucket.get(zh, 0) + 1
    return {ja: max(c.items(), key=lambda kv: kv[1])[0] for ja, c in votes.items()}


def flatten_static(static: dict) -> dict[str, dict]:
    """{table: {field: {ja: zh}}} -> {table: {ja: zh}}."""
    tables: dict[str, dict] = {}
    for table, fields in static.items():
        if not isinstance(fields, dict):
            continue
        flat: dict[str, str] = {}
        for sub in fields.values():
            if not isinstance(sub, dict):
                continue
            for ja, zh in sub.items():
                if isinstance(zh, str) and zh.strip() and ja not in flat:
                    flat[ja] = zh
        if flat:
            tables[table] = flat
    return tables


STATE_FILE = ".sync-state.json"


def load_state(root: Path) -> dict:
    f = root / STATE_FILE
    if not f.is_file():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_state(root: Path, state: dict) -> None:
    (root / STATE_FILE).write_bytes(
        json.dumps(state, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."), help="repo root (contains translations/)")
    ap.add_argument("--dry-run", action="store_true", help="report changes without writing")
    ap.add_argument("--overwrite", action="store_true", help="upstream text wins on conflicting keys")
    ap.add_argument("--only", default=None, help="sync only the named source")
    ap.add_argument("--no-tables", action="store_true", help="skip m_* masterdata tables")
    args = ap.parse_args()

    if args.overwrite and not args.only:
        raise SystemExit(
            "--overwrite 必须配合 --only <上游名> 使用。\n"
            "它会用上游译文改写本地已有条目；三个上游一起覆盖时谁的译文胜出没有意义，\n"
            "所以只允许「指定一个上游」的定向覆盖。先预览：\n"
            "  python tools/sync_upstream.py --dry-run --overwrite --only Blackchocola"
        )

    trans = args.root.resolve() / "translations"
    if not trans.is_dir():
        raise SystemExit(f"translations/ not found under {args.root.resolve()}")

    local_manifest = get_json(str(trans / "manifest" / f"{LANG}.json")) or {}
    local_novels = local_manifest.get("novels") or {}
    local_story_ids = {p.parent.name for p in trans.glob(f"novels/*/{LANG}.json")}
    state = load_state(args.root.resolve())

    grand_added = grand_updated = 0
    changed_files: list[str] = []

    for src in SOURCES:
        if args.only and src["name"] != args.only:
            continue
        base = src["base"].rstrip("/")
        fixes = src.get("fixes") or None
        print(f"[{src['name']}]")
        remote_manifest = get_json(f"{base}/manifest/{LANG}.json") or {}
        # A failed fetch must not be mistaken for "upstream is empty": that would
        # wipe the incremental baseline recorded in .sync-state.json.
        manifest_ok = bool(remote_manifest)
        missing = set((state.get(src["name"]) or {}).get("missing") or [])
        if src["novels"] and not manifest_ok:
            print("  manifest: 上游读取失败，本次跳过该源并保留上次同步点")

        # ---- novels: fetch only stories that are new or changed upstream -----
        if src["novels"] and manifest_ok:
            remote_novels = remote_manifest.get("novels") or {}
            seen = (state.get(src["name"]) or {}).get("novels") or {}
            # On the first run there is no baseline: only fill in what is missing,
            # then record the upstream hashes for later diffing.
            first_run = not seen
            todo = [
                sid for sid, digest in remote_novels.items()
                if sid not in local_story_ids or (not first_run and seen.get(sid) != digest)
            ]
            todo = [sid for sid in todo if sid not in missing]
            new_ids = [sid for sid in todo if sid not in local_story_ids]
            story_add = story_upd = story_lines = 0
            for sid in todo:
                remote = get_json(f"{base}/novels/{sid}/{LANG}.json")
                if not isinstance(remote, dict) or not remote:
                    # listed upstream but missing or empty; remember it so every run
                    # does not report it again as "new"
                    missing.add(sid)
                    continue
                path = trans / "novels" / sid / f"{LANG}.json"
                local = load_local(path)
                merged, added, updated = merge_dict(local, remote, args.overwrite, fixes)
                story_add += added
                story_upd += updated
                if not args.dry_run and merged != local:
                    dump(path, merged)
                    changed_files.append(f"novels/{sid}")
                story_lines += added + updated
            grand_added += story_add
            grand_updated += story_upd
            print(f"  novels: 上游 {len(remote_novels)} 话，新增 {len(new_ids)} 话，"
                  f"更新 {len(todo) - len(new_ids)} 话，新增译文 {story_add} 条"
                  + (f" / 覆盖 {story_upd} 条" if story_upd else ""))

        # ---- flat sections ---------------------------------------------------
        for section in src["sections"]:
            remote = get_json(f"{base}/{section}/{LANG}.json")
            if not isinstance(remote, dict):
                print(f"  {section}: 上游没有或读取失败，跳过")
                continue
            if any(isinstance(v, dict) for v in remote.values()):
                remote = flatten_path_map(remote)
            path = trans / section / f"{LANG}.json"
            local = load_local(path)
            merged, added, updated = merge_dict(local, remote, args.overwrite, fixes)
            prefer = (src.get("prefer") or {}).get(section) or {}
            updated += apply_prefer(merged, prefer, fixes)
            grand_added += added
            grand_updated += updated
            print(f"  {section}: +{added} 条" + (f"，覆盖 {updated} 条" if updated else ""))
            if not args.dry_run and merged != local:
                dump(path, merged)
                changed_files.append(section)

        # ---- m_* masterdata tables ------------------------------------------
        if src["tables"] and not args.no_tables:
            tables = sorted(d.name for d in trans.glob("m_*") if d.is_dir())
            remote_tables = [k for k in remote_manifest if k.startswith("m_")]
            todo_tables = remote_tables or tables
            t_add = t_upd = t_files = 0
            for table in todo_tables:
                remote = get_json(f"{base}/{table}/{LANG}.json")
                if not isinstance(remote, dict):
                    continue
                path = trans / table / f"{LANG}.json"
                local = load_local(path)
                merged, added, updated = merge_dict(local, remote, args.overwrite, fixes)
                t_add += added
                t_upd += updated
                if not args.dry_run and merged != local:
                    dump(path, merged)
                    t_files += 1
                    changed_files.append(table)
            grand_added += t_add
            grand_updated += t_upd
            print(f"  m_* 表: 检查 {len(todo_tables)} 张，新增 {t_add} 条"
                  + (f"，覆盖 {t_upd} 条" if t_upd else "")
                  + (f"，改写 {t_files} 张表" if not args.dry_run else ""))

        # ---- masterdata published as one static bundle -----------------------
        if src.get("static_as_tables"):
            static = get_json(f"{base}/static/{LANG}.json")
            if not isinstance(static, dict):
                print("  static: 上游没有或读取失败，跳过")
            else:
                tables = flatten_static(static)
                t_add = t_upd = t_new = t_files = 0
                for table, remote in sorted(tables.items()):
                    path = trans / table / f"{LANG}.json"
                    local = load_local(path)
                    merged, added, updated = merge_dict(local, remote, args.overwrite, fixes)
                    prefer = ((src.get("prefer") or {}).get("static") or {}).get(table) or {}
                    updated += apply_prefer(merged, prefer, fixes)
                    if not merged:
                        continue
                    t_add += added
                    t_upd += updated
                    if not local:
                        t_new += 1
                    if not args.dry_run and merged != local:
                        dump(path, merged)
                        t_files += 1
                        changed_files.append(table)
                grand_added += t_add
                grand_updated += t_upd
                print(f"  static→m_* 表: {len(tables)} 张，新增 {t_add} 条"
                      + (f"，覆盖 {t_upd} 条" if t_upd else "")
                      + (f"，新建 {t_new} 张表" if t_new else "")
                      + (f"，改写 {t_files} 张表" if not args.dry_run else ""))

        # remember what upstream looked like, so the next run only fetches diffs.
        # Only recorded when the manifest was really fetched: on a network error
        # an empty baseline would be saved over the good one.
        if manifest_ok or not src["novels"]:
            state[src["name"]] = {
                "novels": remote_manifest.get("novels") or {},
                "missing": sorted(missing),
            }

    if not args.dry_run:
        save_state(args.root.resolve(), state)

    print(f"\n汇总: 新增 {grand_added} 条，覆盖 {grand_updated} 条"
          + ("（dry-run，未写入任何文件）" if args.dry_run else f"，改动 {len(changed_files)} 个文件"))
    if args.overwrite and grand_updated:
        print(f"[!] --overwrite 生效：{grand_updated} 条本地译文已被上游改写，提交前先看 git diff")
    if not args.dry_run:
        print("\n下一步:")
        print("  python tools/build_static_from_m.py . zh_Hans")
        print("  python tools/build_manifest.py --root .")
        print("  git add -A && git commit -m 'sync: upstream' && git push")


if __name__ == "__main__":
    main()

