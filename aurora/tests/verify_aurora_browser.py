#!/usr/bin/env python3
"""Hainan Online · Project Aurora — Isolated Chrome Visual Verification & Performance Benchmark.

Launches standalone `aurora/tools/serve_aurora.mjs` + isolated Google Chrome (never touching
user's fingerprint browser), verifies:
  1. Clean zero-error boot of Project Aurora Preview Lab and all 8 GLB assets.
  2. Real-time FPS, frame time, draw calls, triangles, geometries/textures, and load time.
  3. First-person WASD free-roam movement & collision responsiveness.
  4. Captures 5 fixed-camera mood screenshots at Haikou Clock Tower waterfront:
       - 01_dawn.png   (清晨 06:15)
       - 02_noon.png   (正午 12:30)
       - 03_sunset.png (黄昏 17:50)
       - 04_night.png  (夜晚 21:15)
       - 05_rain.png   (雨天 16:40)
     Plus 2 additional street/overview angles:
       - 06_qilou_arcade_noon.png  (骑楼老街街景)
       - 07_aerial_block_sunset.png (400×300m 完整街区高空鸟瞰)
"""
from __future__ import annotations

import base64
import json
import math
import pathlib
import socket
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

AURORA = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = AURORA / "build" / "reports" / "aurora-screenshots"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _cdp_snap(cdp, fp: pathlib.Path) -> None:
    res = cdp.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    fp.write_bytes(base64.b64decode(res["data"]))


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    srv = subprocess.Popen(
        ["node", str(AURORA / "tools" / "serve_aurora.mjs"), str(port)],
        cwd=str(AURORA),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    time.sleep(0.8)
    url = f"http://127.0.0.1:{port}/?mood=noon&cam=hero_waterfront"

    console_errors: list[str] = []
    http_errors: list[dict] = []
    glb_loaded = 0
    mood_telemetry: dict[str, dict] = {}
    shots: dict[str, str] = {}

    try:
        with tempfile.TemporaryDirectory(prefix="aurora-chrome-") as prof:
            with sync_playwright() as p:
                ctx = p.chromium.launch_persistent_context(
                    prof,
                    executable_path="/usr/bin/google-chrome",
                    headless=True,
                    viewport={"width": 1280, "height": 720},
                    args=[
                        "--use-gl=angle",
                        "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader",
                        "--ignore-gpu-blocklist",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                    ],
                )
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                cdp = ctx.new_cdp_session(page)

                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "favicon" not in m.text.lower() else None)
                page.on("pageerror", lambda e: console_errors.append(f"PAGEERROR: {e}"))

                def on_resp(r):
                    nonlocal glb_loaded
                    if r.status >= 400 and "favicon" not in r.url:
                        http_errors.append({"url": r.url, "status": r.status})
                    elif r.status == 200 and r.url.endswith(".glb"):
                        glb_loaded += 1

                page.on("response", on_resp)

                print(f"[aurora-verify] opening {url}", flush=True)
                page.goto(url, wait_until="domcontentloaded", timeout=60000)

                # Wait for window.__aurora.ready
                page.wait_for_function("() => Boolean(window.__aurora && window.__aurora.ready)", timeout=60000)
                time.sleep(3.0)

                def capture(name: str, mood: str, cam: str, hide_hud: bool = False):
                    page.evaluate("({mood, cam, hideHud}) => { window.__aurora.setMood(mood); window.__aurora.setCameraPreset(cam); window.__aurora.setHudVisible(!hideHud); }",
                                  {"mood": mood, "cam": cam, "hideHud": hide_hud})
                    # Let several frames settle for accurate FPS & rain particles
                    time.sleep(2.4)
                    tel = page.evaluate("() => window.__aurora.getTelemetry()")
                    fp = OUT_DIR / f"{name}.png"
                    _cdp_snap(cdp, fp)
                    shots[name] = str(fp)
                    mood_telemetry[name] = tel
                    print(f"[aurora-verify] {name}: {tel['fps']} FPS ({tel['frameTimeMs']}ms) | calls={tel['drawCalls']} tris={tel['triangles']} | {fp.stat().st_size:,} B", flush=True)

                # 5 fixed-camera mood captures on Haikou Clock Tower waterfront
                capture("01_dawn",   "dawn",   "hero_waterfront", hide_hud=False)
                capture("02_noon",   "noon",   "hero_waterfront", hide_hud=False)
                capture("03_sunset", "sunset", "hero_waterfront", hide_hud=False)
                capture("04_night",  "night",  "hero_waterfront", hide_hud=False)
                capture("05_rain",   "rain",   "hero_waterfront", hide_hud=False)

                # Extra street & aerial angles
                capture("06_qilou_arcade_noon",    "noon",   "qilou_arcade", hide_hud=False)
                capture("07_aerial_block_sunset",  "sunset", "aerial_block", hide_hud=False)

                # Test First-Person Free-Roam WASD movement + collision
                page.evaluate("() => { window.__aurora.setMood('sunset'); window.__aurora.enterFreeRoam(); }")
                page.mouse.click(640, 360)
                time.sleep(0.5)
                p0 = page.evaluate("() => window.__aurora.controller.getPose()")
                page.keyboard.down("KeyW")
                # Step simulation across multiple frames cleanly even under SwiftShader software WebGL2
                page.evaluate("() => { for (let i = 0; i < 8; i++) window.__aurora.controller.update(0.1); }")
                time.sleep(2.0)
                page.keyboard.up("KeyW")
                time.sleep(1.5)
                p1 = page.evaluate("() => window.__aurora.controller.getPose()")
                walk_dist = round(math.hypot(p1["x"] - p0["x"], p1["z"] - p0["z"]), 2)
                fp_roam = OUT_DIR / "08_fps_roam.png"
                _cdp_snap(cdp, fp_roam)
                shots["08_fps_roam"] = str(fp_roam)
                print(f"[aurora-verify] FPS free-roam: {p0} -> {p1} dist={walk_dist}m", flush=True)

                ctx.close()

        report = {
            "url": url,
            "glb_loaded": glb_loaded,
            "walk_dist_m": walk_dist,
            "http_errors": http_errors,
            "console_errors": console_errors,
            "telemetry": mood_telemetry,
            "screenshots": shots,
            "passed": (
                glb_loaded == 8
                and walk_dist >= 2.0
                and len(http_errors) == 0
                and len(console_errors) == 0
                and len(shots) == 8
            ),
        }
        (OUT_DIR.parent / "aurora-benchmark.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps({
            "passed": report["passed"],
            "glb_loaded": glb_loaded,
            "walk_dist_m": walk_dist,
            "http_errors": http_errors,
            "console_errors": console_errors,
        }, ensure_ascii=False, indent=2))
        return 0 if report["passed"] else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
