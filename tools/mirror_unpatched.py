#!/usr/bin/env python3
"""Expose tables the plugin cannot patch through `ui_texts`.

The plugin ships a `master_mapping.json` (129 dict types, 128 tables) that says
which MasterData tables it rewrites in place. Twenty-six tables this repo
translates are not in it, and they happen to be the ones behind the side-story
screens: `MSideStoryStages`, `MSideStoryTopCharacters`, `MNovelSideStories`,
the event/training stage tables and the coaching tips. Their text therefore
stayed Japanese even though the translation was already downloaded.

`ui_texts` is a plain "display text -> translation" map the plugin applies to
any on-screen Text, so mirroring those rows there makes them show up without
touching the plugin. Existing `ui_texts` entries win; a disagreement is reported
so it can be fixed in the source table instead of drifting.

Usage:
    python tools/mirror_unpatched.py --root . --check    # CI: does it need a run?
    python tools/mirror_unpatched.py --root .            # apply
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Table directories (m_*) whose MasterData class is missing from the plugin's
# embedded mapping, i.e. rows that only reach the screen through ui_texts.
UNPATCHED = {
    "m_battle_situations", "m_coaching_categories", "m_coaching_quests",
    "m_coaching_result_tips", "m_coaching_tip_groups", "m_coaching_tips",
    "m_event_bonus_quest_stages", "m_event_boss_tickets",
    "m_event_commission_supplied_item_overviews", "m_event_disaster_quest_restricts",
    "m_event_disaster_quests", "m_event_hunt_quest_restricts", "m_event_hunt_quests",
    "m_event_speedrun_quest_restricts", "m_event_speedrun_quests",
    "m_event_training_stages", "m_feature_tips", "m_novel_side_stories",
    "m_recollection_quests", "m_serials", "m_side_stories", "m_side_story_stages",
    "m_side_story_top_characters", "m_stage_effects",
    "m_training_center_top_characters", "m_tryout_quests",
}

# Source-table rows that would overwrite a ui_texts entry with different text.
# The mismatch is real information (two tables translated the same line
# differently) so it is reported and the ui_texts value is kept.
SKIP_VALUE = {"", "-"}


def dump(path: Path, obj) -> None:
    payload = (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    path.write_bytes(payload)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--lang", default="zh_Hans")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when ui_texts is missing mirrored rows")
    args = ap.parse_args()

    trans = args.root.resolve() / "translations"
    ui_path = trans / "ui_texts" / f"{args.lang}.json"
    if not ui_path.is_file():
        raise SystemExit(f"missing {ui_path}")
    ui = json.loads(ui_path.read_bytes().decode("utf-8-sig"))

    added = 0
    conflicts: list[tuple[str, str, str, str]] = []
    for table in sorted(UNPATCHED):
        path = trans / table / f"{args.lang}.json"
        if not path.is_file():
            continue
        rows = json.loads(path.read_bytes().decode("utf-8-sig"))
        for key, value in rows.items():
            if not isinstance(key, str) or not isinstance(value, str):
                continue
            if value in SKIP_VALUE or value == key:
                continue
            current = ui.get(key)
            if current is None:
                ui[key] = value
                added += 1
            elif current != value:
                conflicts.append((table, key, current, value))

    if added and not args.check:
        dump(ui_path, ui)

    print(f"未打表({'='} {len(UNPATCHED)} 张)镜像到 ui_texts：新增 {added} 条"
          + ("（--check，未写入）" if args.check else ""))
    if conflicts:
        print(f"与已有 ui_texts 不一致 {len(conflicts)} 条（保留 ui_texts 的写法）：")
        for table, key, current, value in conflicts[:10]:
            print(f"  [{table}] {key[:40]!r}")
            print(f"    ui_texts: {current[:50]!r}")
            print(f"    表内    : {value[:50]!r}")
    if args.check and added:
        print("\n运行 python tools/mirror_unpatched.py --root . 补齐。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
