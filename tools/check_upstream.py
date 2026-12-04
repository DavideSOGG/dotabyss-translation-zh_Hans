#!/usr/bin/env python3
"""Watch the upstream repos for a new publication, instead of guessing versions.

Why not "game version goes up": ドットアビスX version numbers do not march
forward predictably (1.18.x hotfixes, 1.19.0 normal releases, and it once jumped
1.1.0 -> 1.13.0 when the UI was reworked), and updating your own client first
means nothing — the community package is repacked hours later. The reliable
moment to sync is when an upstream repo actually publishes.

So no version comparison at all, only "changed or not":

  package  https://api.ntr.best/modding/android/mod/dotabyss
           file_md5 + version of the published mod package (this is what
           release.ntr.best/mod/dotabyss renders)
  sources  for each translation repo: the latest commit touching translations/
           (GitHub API) and the sha256 of its manifest/zh_Hans.json

State lives in .upstream-state.json. Nothing is written automatically; when
something changed this prints what it means and (with --report) how many lines
each changed upstream would add / would replace if you forced it.

Usage:
    python tools/check_upstream.py                 # 只看有没有新发布
    python tools/check_upstream.py --report        # + 逐上游的吸收预览
    python tools/check_upstream.py --accept        # 同步/确认完之后推进基线

Exit codes: 0 = nothing new, 2 = upstream published something, 1 = probe failed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

LANG = "zh_Hans"
UA = {
    "User-Agent": "abyss-upstream-watch/1.0",
    "Accept": "application/vnd.github+json",
}
PACKAGE_API = "https://api.ntr.best/modding/android/mod/dotabyss"
GH_COMMITS = "https://api.github.com/repos/{repo}/commits?path=translations&per_page=1"
RAW_MANIFEST = "https://raw.githubusercontent.com/{repo}/refs/heads/main/translations/manifest/{lang}.json"
STATE = ".upstream-state.json"

SOURCES = [
    {"name": "b294", "repo": "b2941582329-lab/dotabyss-translation"},
    {"name": "Blackchocola", "repo": "Blackchocola/dotabyss-translation-zh_Hans"},
    {"name": "ztztfdsf", "repo": "ztztfdsf/dotabyss-x-mod"},
]


def log(msg: str = "") -> None:
    print(msg, flush=True)


def fetch(url: str, timeout: int = 40) -> bytes | None:
    headers = dict(UA)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
                return r.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            continue
    return None


def package_fingerprint() -> dict | None:
    raw = fetch(PACKAGE_API)
    if not raw:
        return None
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    stamp = data.get("last_update")
    when = None
    if isinstance(stamp, (int, float)):
        when = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    return {
        "version": data.get("version"),
        "source_version": data.get("source_version"),
        "file_md5": data.get("file_md5"),
        "published_at": when,
    }


def source_fingerprint(src: dict) -> dict | None:
    repo = src["repo"]
    out: dict = {"repo": repo}
    raw = fetch(GH_COMMITS.format(repo=repo))
    if raw:
        try:
            commits = json.loads(raw.decode("utf-8", "replace"))
            if isinstance(commits, list) and commits:
                first = commits[0]
                out["commit"] = first.get("sha", "")[:40]
                out["commit_date"] = ((first.get("commit") or {}).get("committer") or {}).get("date")
        except ValueError:
            pass
    manifest = fetch(RAW_MANIFEST.format(repo=repo, lang=LANG))
    if manifest:
        out["manifest"] = hashlib.sha256(manifest).hexdigest()
    return out if out.get("commit") or out.get("manifest") else None


def load_state(root: Path) -> dict:
    path = root / STATE
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_state(root: Path, state: dict) -> None:
    (root / STATE).write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def absorb_preview(root: Path, name: str) -> dict:
    """One dry-run pass: how many new lines, how many would replace local text."""
    script = Path(__file__).resolve().parent / "sync_upstream.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--root", str(root), "--dry-run",
         "--overwrite", "--only", name],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m_add = re.search(r"新增 (\d+) 条", out)
    m_upd = re.search(r"覆盖 (\d+) 条", out)
    return {
        "source": name,
        "added": int(m_add.group(1)) if m_add else None,
        "updated": int(m_upd.group(1)) if m_upd else None,
        "ok": proc.returncode == 0,
    }


def diff_sources(old: dict, new: dict) -> list[dict]:
    changes = []
    for name, cur in new.items():
        prev = (old.get("sources") or {}).get(name) or {}
        reasons = []
        if cur.get("commit") and cur.get("commit") != prev.get("commit"):
            reasons.append("commit")
        if cur.get("manifest") and cur.get("manifest") != prev.get("manifest"):
            reasons.append("manifest")
        if reasons or not prev:
            changes.append({"source": name, "reasons": reasons or ["new"], "current": cur, "previous": prev})
    return changes


def report_markdown(pkg_old: dict, pkg_new: dict | None, changes: list[dict],
                    previews: list[dict] | None) -> str:
    lines = ["## 上游发布检查", ""]
    if pkg_new:
        same = (pkg_new.get("file_md5") or "") == (pkg_old.get("file_md5") or "")
        lines.append(
            f"- 汉化包：`{pkg_new.get('version')}`"
            + ("" if same else f"（上一版 `{pkg_old.get('version') or '未记录'}`）")
            + (f"，发布 {pkg_new['published_at']}" if pkg_new.get("published_at") else "")
            + ("，**包内容有变化**" if not same else "，包内容未变")
        )
    else:
        lines.append("- 汉化包：接口不可用")
    if changes:
        lines.append("- 译文仓库变化：")
        for c in changes:
            cur = c["current"]
            detail = []
            if "commit" in c["reasons"]:
                detail.append(f"提交 `{(cur.get('commit') or '')[:7]}`")
            if "manifest" in c["reasons"]:
                detail.append("manifest 变化")
            lines.append(f"  - **{c['source']}**：" + ("、".join(detail) if detail else "首次记录"))
    else:
        lines.append("- 译文仓库：无变化")
    if previews:
        lines += ["", "### 吸收预览（dry-run，只统计不改文件）", "",
                  "| 上游 | 新增条目 | 会覆盖本地译文 |", "|---|---|---|"]
        for p in previews:
            lines.append(f"| {p['source']}{'' if p['ok'] else '（失败）'} | {p['added']} | {p['updated']} |")
        lines += ["", "确认后：", "", "```bash",
                  "python tools/sync_upstream.py --overwrite --only <source>",
                  "git diff --stat && git diff -- translations/ | head",
                  "python tools/fix_vocab.py --root .",
                  "python tools/build_static_from_m.py . zh_Hans && python tools/build_manifest.py --root .",
                  "python tools/check_upstream.py --accept",
                  "```"]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--report", action="store_true", help="对变化的上游跑一次吸收预览")
    ap.add_argument("--accept", action="store_true", help="把当前指纹写回基线")
    ap.add_argument("--summary", type=Path, default=None, help="把报告写到该文件（CI summary）")
    args = ap.parse_args()

    root = args.root.resolve()
    state = load_state(root)
    pkg_old = state.get("package") or {}
    src_old = state.get("sources") or {}

    pkg_new = package_fingerprint()
    if pkg_new is None:
        log("[warn] 汉化包接口不可用，只看译文仓库")
    srcs = {}
    for src in SOURCES:
        fp = source_fingerprint(src)
        if fp is None:
            log(f"[warn] {src['name']}: 提交/manifest 都读不到，跳过")
            continue
        srcs[src["name"]] = fp

    if pkg_new is None and not srcs:
        log("没有任何可用的上游信息")
        return 1

    pkg_changed = bool(pkg_new) and (pkg_old.get("file_md5") != pkg_new.get("file_md5"))
    changes = diff_sources({"sources": src_old}, srcs)

    log("上游状态：")
    if pkg_new:
        log(f"  汉化包 {pkg_new.get('version')}  md5 {(pkg_new.get('file_md5') or '')[:12]}"
            + ("  ← 有变化" if pkg_changed else ""))
    for name, fp in srcs.items():
        old = src_old.get(name) or {}
        mark = ""
        if fp.get("manifest") != old.get("manifest") or fp.get("commit") != old.get("commit"):
            mark = "  ← 有变化"
        log(f"  {name:<14} 提交 {(fp.get('commit') or '?')[:7]}  manifest {(fp.get('manifest') or '?')[:8]}{mark}")

    changed = pkg_changed or bool(changes)
    previews = None
    if args.report and changes:
        previews = [absorb_preview(root, c["source"]) for c in changes]

    md = report_markdown(pkg_old, pkg_new, changes, previews)
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(md, encoding="utf-8")
        log(f"报告 -> {args.summary}")

    if not changed:
        log("\n没有新发布")
        return 0

    log("\n检测到新发布：")
    # Human-readable tag for the issue title. It must change whenever the
    # publication changes, otherwise a second publish with the same source set
    # would look like the same event and get skipped.
    digest = hashlib.sha256(
        json.dumps(
            {c["source"]: [c["current"].get("commit"), c["current"].get("manifest")] for c in changes},
            sort_keys=True,
        ).encode()
        + ((pkg_new or {}).get("file_md5") or "").encode()
    ).hexdigest()[:8]
    if pkg_new:
        log(f"VERSION={pkg_new.get('version')}")
    log(f"TAG={digest}")
    if changes:
        log(f"SOURCES={','.join(c['source'] for c in changes)}")
        log("\n同步/吸收：")
        log("  python tools/sync_upstream.py            # 只补新增（幂等，可先干跑）")
        log("  python tools/sync_upstream.py --dry-run --overwrite --only <source>   # 看会覆盖多少")
        log("  python tools/sync_upstream.py --overwrite --only <source>             # 确认后执行")
        if previews:
            log("")
            for p in previews:
                log(f"  {p['source']:<14} 新增 {p['added']} 条 / 会覆盖 {p['updated']} 条")

    if args.accept:
        state = {
            "accepted_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "package": pkg_new or pkg_old,
            "sources": srcs,
        }
        save_state(root, state)
        log(f"\n基线已更新：汉化包 {state['package'].get('version')}，"
            f"{len(srcs)} 个仓库指纹已记录")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
