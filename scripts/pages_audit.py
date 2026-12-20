#!/usr/bin/env python3
"""Build a truthful GitHub Pages handoff for the native 8815 project.

Pages can publish documentation and build metadata. The signed 8815 runtime stays
outside Git and is intentionally not copied into the static artifact.
"""
from __future__ import annotations
import json, os, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PARTS = (".env", ".pem", ".key", ".p12", ".private.zip", ".private.tar")
FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".private.zip", ".private.tar", ".sqlite", ".db")
REQUIRED = ("README.md", "8815/bootstrap.py", "8815/start.command", "8815/bundle/runtime/entry.mjs")

def tracked():
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [Path(p) for p in out.decode().split("\0") if p]

def main() -> int:
    files = tracked()
    missing = [p for p in REQUIRED if Path(p) not in files]
    leaks = []
    for p in files:
        s = p.as_posix().lower()
        if any(part in s for part in FORBIDDEN_PARTS) or s.endswith(FORBIDDEN_SUFFIXES):
            leaks.append(s)
    if missing or leaks:
        print(json.dumps({"ok": False, "missing": missing, "forbidden": leaks}, ensure_ascii=False))
        return 1
    entry = (ROOT / "8815/bundle/runtime/entry.mjs").read_text(encoding="utf-8")
    native_only = "location.port!=='8818'" in entry and "__hoBridge" in entry
    payload = {
        "schema": "hainan-online.pages-audit.v1",
        "ok": True,
        "branch": os.environ.get("GITHUB_REF_NAME", "local"),
        "commit": os.environ.get("GITHUB_SHA") or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "buildTime": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "trackedFiles": len(files),
        "privateRuntimeExcluded": True,
        "nativeRuntimeGuardPresent": native_only,
        "staticPagesPlayable": False,
        "reason": "8815 requires the signed external Mac runtime and a loopback 8818 service; GitHub Pages cannot host or start that service.",
    }
    if not native_only:
        print(json.dumps({"ok": False, "reason": "native runtime guard missing"}))
        return 1
    out = Path(os.environ.get("PAGES_OUT", ROOT / ".pages-build"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "build-info.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
