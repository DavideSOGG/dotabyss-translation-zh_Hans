#!/usr/bin/env python3
"""Self-test for the upstream merge rules in tools/sync_upstream.py.

The weekly workflow runs this before touching translations/. It encodes the
guarantees the repo relies on when several upstream repos update at different
times:

  * an existing local translation is never replaced by an upstream one
    (unless --overwrite is given, which is limited to one named source);
  * upstream can only add keys, never remove or rename them;
  * blank/whitespace upstream values are ignored;
  * shape adapters (path-keyed ui_texts, table/field static) are lossless;
  * the per-source wording fix list rewrites upstream text, not local text.

Run: python tools/test_sync_safety.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync_upstream as s  # noqa: E402

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}")
        FAILED.append(name)


def test_local_wins() -> None:
    print("merge: 本地译文优先")
    local = {"こんにちは": "你好", "ありがとう": "谢谢"}
    remote = {"こんにちは": "哈喽", "ありがとう": "感谢", "おはよう": "早上好"}
    merged, added, updated = s.merge_dict(local, remote, overwrite=False)
    check("相同 key 保留本地译文", merged["こんにちは"] == "你好", merged["こんにちは"])
    check("只统计新增 1 条", added == 1, str(added))
    check("未给出 --overwrite 时改写 0 条", updated == 0, str(updated))
    check("新增 key 进入结果", merged["おはよう"] == "早上好")
    check("本地 key 一个不少", set(local) <= set(merged))


def test_never_removes() -> None:
    print("merge: 上游删除不会删本地")
    local = {"a": "甲", "b": "乙", "c": "丙"}
    remote: dict[str, str] = {}
    merged, added, updated = s.merge_dict(local, remote, overwrite=False)
    check("空上游不删任何条目", merged == local, str(merged))
    check("新增/改写均为 0", added == 0 and updated == 0)


def test_blank_ignored() -> None:
    print("merge: 空值不写入")
    local = {"a": "甲"}
    remote = {"b": "", "c": "   ", "d": None, "e": "戊"}  # type: ignore[dict-item]
    merged, added, _ = s.merge_dict(local, remote, overwrite=False)
    check("空串/空白/None 被跳过", set(merged) == {"a", "e"}, str(sorted(merged)))
    check("只把有内容的条目算作新增", added == 1, str(added))


def test_overwrite_counts() -> None:
    print("merge: --overwrite 会改写且计数")
    local = {"a": "甲", "b": "乙"}
    remote = {"a": "甲改", "b": "乙", "c": "丙"}
    merged, added, updated = s.merge_dict(local, remote, overwrite=True)
    check("改写 1 条", updated == 1, str(updated))
    check("改写生效", merged["a"] == "甲改", merged["a"])
    check("相同的 key 不算改写", merged["b"] == "乙")


def test_fixes_scope() -> None:
    print("merge: 用词收敛只作用于上游文本")
    local = {"x": "透过本地修正"}
    remote = {"x": "透过上游", "y": "透过另一个"}
    merged, _, _ = s.merge_dict(local, remote, overwrite=False, fixes={"透过": "通过"})
    check("本地译文不被 fix 改写", merged["x"] == "透过本地修正", merged["x"])
    check("上游新增文本被收敛", merged["y"] == "通过另一个", merged["y"])


def test_flatten_path_map() -> None:
    print("flatten: 路径键 ui_texts -> 扁平")
    remote = {
        "*": {"こんにちは": "你好"},
        "*/*": {"こんにちは": "你好", "ありがとう": "谢谢"},
        "*/*/*": {"こんにちは": "哈喽"},  # 少数派写法
        "Scene_X": {"ありがとう": "多谢"},
        "broken": "not-a-dict",
    }
    flat = s.flatten_path_map(remote)
    check("路径被压掉，只剩原文键", set(flat) == {"こんにちは", "ありがとう"}, str(sorted(flat)))
    check("同一原文取出现次数最多的译文", flat["こんにちは"] == "你好", flat["こんにちは"])
    check("并列时结果稳定（同票数取任一但不丢 key）", flat["ありがとう"] in {"谢谢", "多谢"})
    check("非 dict 条目被忽略", "not-a-dict" not in flat)


def test_flatten_static() -> None:
    print("flatten: static 表/字段 -> m_* 扁平")
    static = {
        "m_items": {
            "name": {"剣": "剑"},
            "description": {"剣": "一把剑", "盾": "盾"},
            "empty": {},
        },
        "m_broken": "not-a-dict",
        "m_empty": {},
    }
    tables = s.flatten_static(static)
    check("只保留有内容的表", set(tables) == {"m_items"}, str(sorted(tables)))
    check("字段被合并", set(tables["m_items"]) == {"剣", "盾"}, str(sorted(tables["m_items"])))
    check("同 key 跨字段先到先得", tables["m_items"]["剣"] == "剑", tables["m_items"]["剣"])


def test_overwrite_requires_only() -> None:
    print("cli: --overwrite 必须指定来源")
    script = Path(__file__).resolve().parent / "sync_upstream.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--overwrite", "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    check("未指定 --only 时退出", proc.returncode != 0, str(proc.returncode))
    check("报错说明指向定向覆盖", "--only" in (proc.stdout + proc.stderr),
          (proc.stdout + proc.stderr)[:120])


def main() -> int:
    test_local_wins()
    test_never_removes()
    test_blank_ignored()
    test_overwrite_counts()
    test_fixes_scope()
    test_flatten_path_map()
    test_flatten_static()
    test_overwrite_requires_only()
    print()
    if FAILED:
        print(f"FAILED: {len(FAILED)} 项 -> {', '.join(FAILED)}")
        return 1
    print("merge safety: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
