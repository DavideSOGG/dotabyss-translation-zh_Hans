#!/usr/bin/env python3
"""Detect a new game version and print what each upstream would change.

Why a version trigger instead of a calendar: the upstream translation repos are
driven by game releases. When ドットアビスX moves from 1.18.0 to 1.19.0 every
maintained repo repacks and publishes within days — that is exactly when new
lines appear. Between releases a fixed schedule only produces noise.

Two probes:

  local   reads the installed game (Unity keeps PlayerSettings.bundleVersion in
          <Game>_Data/globalgamemanagers, next to the version history list)
  remote  GET https://api.ntr.best/modding/android/mod/dotabyss — the same JSON
          the release page at https://release.ntr.best/mod/dotabyss renders
          (Android and PC builds ship the same game version)

State lives in .game-version.json. Nothing is written automatically: when a new
version shows up this script only *reports*, then you decide whether to absorb
one upstream's corrections with

    python tools/sync_upstream.py --dry-run --overwrite --only <source>

and afterwards record the new baseline with --accept.

Usage:
    python tools/check_game_version.py --local "F:/DMM Games/ドットアビスX for GAMES PLAYER/dotabyss_x_cl"
    python tools/check_game_version.py --remote
    python tools/check_game_version.py --remote --report          # + absorb preview
    python tools/check_game_version.py --remote --report --accept # 吸收完再更新基线

Exit codes: 0 = no change, 2 = a newer version was detected, 1 = error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

LANG = "zh_Hans"
API = "https://api.ntr.best/modding/android/mod/dotabyss"
PAGE = "https://release.ntr.best/mod/dotabyss"
STATE = ".game-version.json"
UA = {"User-Agent": "abyss-version-check/1.0", "Accept": "application/json"}
VERSION_RE = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")


def log(msg: str) -> None:
    print(msg, flush=True)


def parse_version(text: str) -> tuple[int, int, int] | None:
    m = VERSION_RE.search(text or "")
    if not m:
        return None
    return tuple(int(x) for x in m.group(1).split("."))  # type: ignore[return-value]


def fetch_json(url: str, timeout: int = 30) -> dict | None:
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except (urllib.error.HTTPError, urllib.error.URLError, ValueError, TimeoutError):
            continue
    return None


def remote_info() -> dict | None:
    data = fetch_json(API)
    if not isinstance(data, dict):
        return None
    version = data.get("version") or data.get("source_version")
    if not isinstance(version, str) or not parse_version(version):
        return None
    stamp = data.get("last_update")
    when = None
    if isinstance(stamp, (int, float)):
        when = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    return {
        "version": version,
        "source_version": data.get("source_version"),
        "published_at": when,
        "file_size": data.get("file_size"),
        "channel": "mod",
    }


def local_info(game_dir: Path) -> dict | None:
    """Read the installed game's bundle version from globalgamemanagers.

    Unity serialises PlayerSettings near the head of that file: engine version
    first (6000.3.8), then api levels as "1.0", then `bundleVersion`. Further
    down the same file there is an "absfuser/apphash/<version>" history list
    which contains old versions and a leftover "99.99.0", so taking the max
    would be wrong — read the head instead.
    """
    if not game_dir.is_dir():
        return None
    candidates = sorted(game_dir.glob("*_Data/globalgamemanagers"))
    for path in candidates:
        try:
            head = path.open("rb").read(64 * 1024).decode("latin-1")
        except OSError:
            continue
        for raw in VERSION_RE.findall(head):
            parsed = tuple(int(x) for x in raw.split("."))
            if parsed[0] >= 2000:  # Unity engine version
                continue
            return {"version": raw, "probed": str(path)}
    return None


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


def absorb_preview(root: Path) -> list[dict]:
    """Ask the sync tool what --overwrite from each upstream would change."""
    script = Path(__file__).resolve().parent / "sync_upstream.py"
    sources = []
    for name in ("b294", "Blackchocola", "ztztfdsf"):
        proc = subprocess.run(
            [sys.executable, str(script), "--root", str(root), "--dry-run",
             "--overwrite", "--only", name],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        m_add = re.search(r"新增 (\d+) 条", out)
        m_upd = re.search(r"覆盖 (\d+) 条", out)
        sources.append({
            "source": name,
            "added": int(m_add.group(1)) if m_add else None,
            "updated": int(m_upd.group(1)) if m_upd else None,
            "ok": proc.returncode == 0,
        })
    return sources


def report_markdown(state: dict, remote: dict | None, local: dict | None,
                    newer: bool, sources: list[dict] | None) -> str:
    lines = ["## 游戏版本检查", ""]
    lines.append(f"- 记录基线：`{state.get('game_version', '(未记录)')}`")
    if remote:
        lines.append(f"- 线上最新：`{remote['version']}`"
                     + (f"（{remote['published_at']} 发布）" if remote.get("published_at") else ""))
    if local:
        lines.append(f"- 本机安装：`{local['version']}`")
    lines.append(f"- 结论：{'**检测到新版本**' if newer else '无变化'}")
    if sources:
        lines += ["", "### 定向吸收预览（--overwrite，只统计不改文件）", "",
                  "| 上游 | 新增条目 | 会覆盖本地译文 |", "|---|---|---|"]
        for s in sources:
            mark = "" if s["ok"] else "（失败）"
            lines.append(f"| {s['source']}{mark} | {s['added']} | {s['updated']} |")
        lines += ["", "确认要吸收某个上游时：",
                  "", "```bash",
                  "python tools/sync_upstream.py --dry-run --overwrite --only <source>  # 再预览一次",
                  "python tools/sync_upstream.py --overwrite --only <source>",
                  "git diff --stat && git diff -- translations/ | head",
                  "python tools/fix_vocab.py --root .",
                  "python tools/build_static_from_m.py . zh_Hans && python tools/build_manifest.py --root .",
                  "python tools/check_game_version.py --accept    # 吸收完再推进基线",
                  "```"]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."), help="repo root")
    ap.add_argument("--local", type=Path, default=None, help="游戏安装目录（含 *_Data/globalgamemanagers）")
    ap.add_argument("--remote", action="store_true", help="查询线上发布版本")
    ap.add_argument("--report", action="store_true", help="版本前进时打印各上游的吸收预览")
    ap.add_argument("--accept", action="store_true", help="把当前版本写回基线")
    ap.add_argument("--summary", type=Path, default=None, help="同时把报告写到该文件（CI summary）")
    args = ap.parse_args()

    root = args.root.resolve()
    state = load_state(root)
    base = parse_version(state.get("game_version", "")) if state.get("game_version") else None

    local = local_info(args.local) if args.local else None
    if args.local and not local:
        log(f"  [warn] 没从 {args.local} 读到版本号（找 *_Data/globalgamemanagers）")
    remote = remote_info() if args.remote else None
    if args.remote and not remote:
        log("  [warn] 线上版本接口不可用，只比较本地")

    candidates = [(name, info["version"]) for name, info in
                  (("local", local), ("remote", remote)) if info]
    if not candidates:
        log("没有任何可用的版本来源：给 --local 或 --remote")
        return 1

    log(f"基线: {state.get('game_version', '(未记录)')}")
    for name, version in candidates:
        log(f"{name}: {version}")

    newer = False
    for name, version in candidates:
        parsed = parse_version(version)
        if parsed and (base is None or parsed > base):
            newer = True
        elif parsed and base is not None and parsed < base:
            log(f"  [note] {name} 版本落后于基线（游戏本体还没更新，或线上还没跟上）")

    sources = absorb_preview(root) if (args.report and newer) else None
    md = report_markdown(state, remote, local, newer, sources)
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(md, encoding="utf-8")
        log(f"报告 -> {args.summary}")

    if newer:
        log("\n检测到新版本：上游大概率已经跟进，可以跑一次吸收预览")
        log(f"VERSION={(remote or local)['version']}")
        if sources:
            log("")
            for s in sources:
                log(f"  {s['source']:<14} 新增 {s['added']} 条 / 会覆盖 {s['updated']} 条")
            log("\n确认吸收某个上游：python tools/sync_upstream.py --overwrite --only <source>")
        else:
            log("  python tools/check_game_version.py --remote --report")
        if args.accept:
            state.update({
                "game_version": (remote or local)["version"],
                "source": "api.ntr.best/modding/android/mod/dotabyss" if remote else "local",
                "checked_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            })
            save_state(root, state)
            log(f"基线已更新为 {state['game_version']}")
        return 2

    log("版本无变化")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
