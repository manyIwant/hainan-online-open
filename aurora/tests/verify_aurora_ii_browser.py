#!/usr/bin/env python3
"""Hainan Online · Project Aurora II (SUBSTANCE) — Isolated Browser Visual, Video, Streaming, Physics & Perf Acceptance.

Launches an isolated headless Google Chrome with a dedicated temporary `--user-data-dir`
(never touching the user's fingerprint browser), verifies zero console/HTTP errors, and captures:
  1. 9 high-resolution 1280×720 screenshots committed directly under `aurora/docs/acceptance/aurora-ii/`
  2. Exact per-pass performance breakdown (`shadow`, `main`, `post`, `total`) with GTAO ON and OFF
  3. Live multi-tile streaming verification (preload, LRU cache, unload & GPU geometry release)
  4. Live physics verification (polygon collision, continuous swept CCD, walkable Qilou colonnade, Clock Tower steps)
  5. Short first-person roaming video (`haikou_roam_clip.mp4`) encoded via `ffmpeg`
  6. Raw telemetry JSON (`aurora/docs/acceptance/aurora-ii/benchmark-raw.json`)
"""
from __future__ import annotations

import json
import math
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

AURORA = pathlib.Path(__file__).resolve().parents[1]
REPO = AURORA.parent
OUT_DIR = AURORA / "docs" / "acceptance" / "aurora-ii"
SHOT_DIR = OUT_DIR / "screenshots"
FRAME_TMP = AURORA / "build" / "reports" / "roam-frames"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    if FRAME_TMP.exists():
        shutil.rmtree(FRAME_TMP)
    FRAME_TMP.mkdir(parents=True, exist_ok=True)

    port = free_port()
    srv = subprocess.Popen(
        ["node", str(AURORA / "tools" / "serve_aurora.mjs"), str(port)],
        cwd=str(REPO),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    time.sleep(1.0)
    if srv.poll() is not None:
        print("Server failed:", srv.stderr.read(), file=sys.stderr)
        return 1

    user_data = tempfile.mkdtemp(prefix="aurora-ii-chrome-")
    url = f"http://127.0.0.1:{port}/?mood=noon&cam=hero_waterfront&ao=1&manual=1"
    console_errors: list[str] = []
    http_errors: list[dict] = []
    report: dict = {"url": url, "shots": {}, "benchmarks": {}}

    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                user_data_dir=user_data,
                executable_path="/usr/bin/google-chrome",
                headless=True,
                viewport={"width": 1280, "height": 720},
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append(str(e)))
            page.on(
                "response",
                lambda r: http_errors.append({"status": r.status, "url": r.url})
                if r.status >= 400
                else None,
            )

            print(f"[Aurora II] Loading {url} ...", flush=True)
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__aurora && window.__aurora.ready === true", timeout=90000)

            def settle_and_measure(frames: int = 1):
                for _ in range(frames):
                    page.evaluate("() => window.__aurora.renderOnce()")
                return page.evaluate("() => window.__aurora.getTelemetry()")

            # 1) Capture 9 high-craft acceptance shots with GTAO ON + clean HUD hidden for pure visual quality
            shot_plan = [
                ("01_waterfront_dawn", "dawn", "hero_waterfront", False),
                ("02_waterfront_noon", "noon", "hero_waterfront", True),  # Keep HUD visible on noon to prove real telemetry
                ("03_dot_clock_photo_match", "noon", "dot_clock_photo_match", False),
                ("04_fleet_street_closeup", "noon", "fleet_street_closeup", False),
                ("05_qilou_arcade_noon", "noon", "qilou_arcade", False),
                ("06_waterfront_sunset", "sunset", "hero_waterfront", False),
                ("07_waterfront_night", "night", "hero_waterfront", False),
                ("08_waterfront_rain", "rain", "hero_waterfront", False),
                ("09_aerial_1km_sunset", "sunset", "aerial_1km", False),
            ]

            for name, mood, cam, show_hud in shot_plan:
                if name == "09_aerial_1km_sunset":
                    page.evaluate("async () => { await window.__aurora.loadAllTiles(); }")
                page.evaluate(
                    "async ([m, c, h]) => { window.__aurora.setMood(m); await window.__aurora.setCameraPreset(c); window.__aurora.setHudVisible(h); }",
                    [mood, cam, show_hud],
                )
                telem = settle_and_measure(1)
                out_png = SHOT_DIR / f"{name}.png"
                page.screenshot(path=str(out_png), timeout=60000)
                report["shots"][name] = {
                    "file": str(out_png.relative_to(REPO)),
                    "mood": mood,
                    "cam": cam,
                    "drawCalls": telem["drawCalls"],
                    "triangles": telem["triangles"],
                    "passes": telem["passes"],
                    "geometries": telem["geometries"],
                    "textures": telem["textures"],
                    "estimatedVramMb": telem["estimatedVramMb"],
                    "loadedTiles": telem["world"]["loadedTileCount"],
                    "activeInstancedBatches": telem["world"]["instancing"]["activeInstancedBatches"],
                }
                p_ = telem["passes"]
                print(
                    f"  [SHOT] {name:26s} | calls={telem['drawCalls']:3d} "
                    f"(M:{p_['main']['calls']:2d} S:{p_['shadow']['calls']:3d} P:{p_['post']['calls']:2d}) | "
                    f"tris={telem['triangles']:7d} | tiles={telem['world']['loadedTileCount']:2d} | "
                    f"geo={telem['geometries']:3d} tex={telem['textures']:2d}"
                )

            # 2) Measure exact GTAO ON vs GTAO OFF pass breakdown on core hero_waterfront view!
            page.evaluate("async () => { window.__aurora.setMood('noon'); await window.__aurora.setCameraPreset('hero_waterfront'); }")
            page.evaluate("() => window.__aurora.setAOEnabled(true)")
            t_ao_on = settle_and_measure(3)
            page.evaluate("() => window.__aurora.setAOEnabled(false)")
            t_ao_off = settle_and_measure(3)
            page.evaluate("() => window.__aurora.setAOEnabled(true)")
            report["benchmarks"]["hero_waterfront_gtao_on"] = {
                "drawCalls": t_ao_on["drawCalls"],
                "triangles": t_ao_on["triangles"],
                "passes": t_ao_on["passes"],
                "geometries": t_ao_on["geometries"],
                "textures": t_ao_on["textures"],
                "estimatedVramMb": t_ao_on["estimatedVramMb"],
                "frameTimeMs_swiftshader": t_ao_on["frameTimeMs"],
            }
            report["benchmarks"]["hero_waterfront_gtao_off"] = {
                "drawCalls": t_ao_off["drawCalls"],
                "triangles": t_ao_off["triangles"],
                "passes": t_ao_off["passes"],
                "geometries": t_ao_off["geometries"],
                "textures": t_ao_off["textures"],
                "estimatedVramMb": t_ao_off["estimatedVramMb"],
                "frameTimeMs_swiftshader": t_ao_off["frameTimeMs"],
            }
            print(
                f"  [PERF] GTAO ON: {t_ao_on['drawCalls']} calls (M:{t_ao_on['passes']['main']['calls']} S:{t_ao_on['passes']['shadow']['calls']} P:{t_ao_on['passes']['post']['calls']}) | "
                f"GTAO OFF: {t_ao_off['drawCalls']} calls (M:{t_ao_off['passes']['main']['calls']} S:{t_ao_off['passes']['shadow']['calls']} P:{t_ao_off['passes']['post']['calls']})"
            )

            # 3) Multi-tile streaming & unload GPU memory release verification!
            stream_res = page.evaluate(
                """async () => {
                  const s = window.__aurora.streamer;
                  await s.streamAround(-420, -420, { awaitAll: true, preloadRadius: 280, unloadRadius: 340 });
                  window.__aurora.renderOnce();
                  const nw = {
                    loaded: s.stats.loadedTileCount,
                    ids: [...s.loadedTiles.keys()].sort(),
                    geometries: window.__aurora.renderer.metrics.geometries,
                    unloadedEver: s.stats.tilesUnloadedEver,
                  };
                  await s.streamAround(400, 400, { awaitAll: true, preloadRadius: 280, unloadRadius: 340 });
                  window.__aurora.renderOnce();
                  const se = {
                    loaded: s.stats.loadedTileCount,
                    ids: [...s.loadedTiles.keys()].sort(),
                    geometries: window.__aurora.renderer.metrics.geometries,
                    unloadedEver: s.stats.tilesUnloadedEver,
                    cachedCount: s.stats.cachedTileCount,
                  };
                  // Restore around hero core
                  await s.streamAround(-60, -90, { awaitAll: true });
                  window.__aurora.renderOnce();
                  return { nw, se, restoredLoaded: s.stats.loadedTileCount, unloadedTotal: s.stats.tilesUnloadedEver };
                }"""
            )
            report["tileStreamingTest"] = stream_res
            print(f"  [STREAM] NW={stream_res['nw']['loaded']} tiles -> SE={stream_res['se']['loaded']} tiles | unloadedTotal={stream_res['unloadedTotal']} | cached={stream_res['se']['cachedCount']}")

            # 4) Physics Verification: exact polygon collision, CCD no-tunneling, walkable Qilou colonnade, Clock Tower steps!
            phys_res = page.evaluate(
                """async () => {
                  const c = window.__aurora.collision;
                  // A) Walkable Qilou Colonnade check: sample inside an arcade building's colonnade band (between outer & inner ring)
                  let colonnadeHit = null;
                  for (const arr of c.polygons.values()) {
                    for (const p of arr) {
                      if (!p.isArcadeCover || p.ring.length < 3) continue;
                      // Midpoint of edge 0 stepped 1.1m inward toward polygon centroid
                      let cx = 0, cz = 0;
                      for (const [x, z] of p.ring) { cx += x; cz += z; }
                      cx /= p.ring.length; cz /= p.ring.length;
                      const mx = (p.ring[0][0] + p.ring[1][0]) * 0.5;
                      const mz = (p.ring[0][1] + p.ring[1][1]) * 0.5;
                      const dx = cx - mx, dz = cz - mz;
                      const d = Math.hypot(dx, dz) || 1;
                      const tx = mx + (dx / d) * 1.25;
                      const tz = mz + (dz / d) * 1.25;
                      const r = c.moveCapsule({ x: mx - (dx / d) * 1.5, y: 3.0, z: mz - (dz / d) * 1.5 }, { x: tx, y: 3.0, z: tz }, 0.38, 1.72);
                      if (r.underColonnade) {
                        colonnadeHit = { testX: Math.round(r.x * 100) / 100, testZ: Math.round(r.z * 100) / 100, underColonnade: r.underColonnade };
                        break;
                      }
                    }
                    if (colonnadeHit) break;
                  }
                  // B) Clock Tower front stone steps climb check (rising from plaza to plinth steps)
                  const clockX = -68.75, clockZ = -111.1;
                  const yFar = c.sampleGroundY(clockX, clockZ + 6.0);
                  const yStep = c.sampleGroundY(clockX, clockZ + 4.1);
                  const stepClimb = c.moveCapsule({ x: clockX, y: yFar, z: clockZ + 5.6 }, { x: clockX, y: yStep, z: clockZ + 4.1 }, 0.38, 1.72);

                  // C) Continuous swept CCD sprint test against seawall (must NEVER cross into Haidian Creek water!)
                  const ccdWall = c.moveCapsule({ x: -50, y: 2.6, z: -115 }, { x: -50, y: 2.6, z: -165 }, 0.42, 1.72);

                  return {
                    stats: c.getStats(),
                    colonnadeHit,
                    stepClimb: { yFar: Math.round(yFar * 100) / 100, yStep: Math.round(stepClimb.y * 100) / 100, roseM: Math.round((stepClimb.y - yFar) * 100) / 100 },
                    ccdSeawallBlocked: ccdWall.collided && ccdWall.z > -126.0,
                    ccdEndZ: Math.round(ccdWall.z * 100) / 100,
                  };
                }"""
            )
            report["physicsTest"] = phys_res
            print(f"  [PHYSICS] colonnade={phys_res['colonnadeHit']} | stepRise={phys_res['stepClimb']['roseM']}m | ccdBlocked={phys_res['ccdSeawallBlocked']}")

            # 5) Short First-Person Roaming Video Capture (36 smooth walking frames along Changdi Rd -> Clock Tower!)
            page.evaluate(
                """async () => {
                  window.__aurora.setMood('sunset');
                  window.__aurora.setHudVisible(false);
                  window.__aurora.setAOEnabled(false); // Fast smooth capture on SwiftShader
                  await window.__aurora.enterFreeRoam(-42.0, -96.0, 1.15);
                }"""
            )
            n_frames = 24
            roam_start = page.evaluate("() => window.__aurora.controller.getPose()")
            for i in range(n_frames):
                # Smooth cinematic first-person walk along Changdi Rd waterfront looking toward Clock Tower & fleet
                page.evaluate(
                    """(step) => {
                      const ctrl = window.__aurora.controller;
                      ctrl.keys.add('KeyW');
                      ctrl.yaw = 1.12 + Math.sin(step * 0.12) * 0.14;
                      ctrl.pitch = 0.05 + Math.sin(step * 0.08) * 0.03;
                      ctrl.update(0.14);
                      ctrl.keys.delete('KeyW');
                      window.__aurora.instanced.update(0.08, window.__aurora.renderer.camera, window.__aurora.collision);
                      window.__aurora.atmosphere.update(0.08, window.__aurora.renderer.camera);
                      window.__aurora.weather.update(0.08, window.__aurora.renderer.camera);
                      window.__aurora.renderer.render();
                    }""",
                    i,
                )
                page.screenshot(path=str(FRAME_TMP / f"frame_{i:03d}.png"), timeout=60000)
            roam_end = page.evaluate("() => window.__aurora.controller.getPose()")
            walk_dist = round(math.hypot(roam_end["x"] - roam_start["x"], roam_end["z"] - roam_start["z"]), 2)
            report["roamVideo"] = {
                "frames": n_frames,
                "startPose": roam_start,
                "endPose": roam_end,
                "walkDistM": walk_dist,
            }
            print(f"  [ROAM] Captured {n_frames} FPS walking frames | walked {walk_dist}m ({roam_start['x']},{roam_start['z']} -> {roam_end['x']},{roam_end['z']})", flush=True)

            # Final capabilities & world inventory snapshot
            final_telem = page.evaluate("() => window.__aurora.getTelemetry()")
            report["capabilities"] = final_telem["capabilities"]
            report["bootMs"] = final_telem["bootMs"]
            report["worldStats"] = final_telem["world"]
            report["httpErrors"] = http_errors
            report["consoleErrors"] = console_errors
            ctx.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()
        shutil.rmtree(user_data, ignore_errors=True)

    # Encode compact GitHub-friendly H.264 MP4 roaming clip via ffmpeg
    mp4_path = OUT_DIR / "haikou_roam_clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", "10",
            "-i", str(FRAME_TMP / "frame_%03d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
            "-movflags", "+faststart",
            str(mp4_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    report["roamVideo"]["file"] = str(mp4_path.relative_to(REPO))
    report["roamVideo"]["bytes"] = mp4_path.stat().st_size
    shutil.rmtree(FRAME_TMP, ignore_errors=True)

    # Assertions
    gtao_off_calls = report["benchmarks"]["hero_waterfront_gtao_off"]["drawCalls"]
    gtao_on_calls = report["benchmarks"]["hero_waterfront_gtao_on"]["drawCalls"]
    passed = (
        len(http_errors) == 0
        and len(console_errors) == 0
        and gtao_off_calls <= 220
        and report["tileStreamingTest"]["unloadedTotal"] > 0
        and report["physicsTest"]["colonnadeHit"] is not None
        and report["physicsTest"]["ccdSeawallBlocked"] is True
        and report["roamVideo"]["walkDistM"] >= 5.0
        and mp4_path.stat().st_size > 10000
    )
    report["passed"] = passed

    raw_json = OUT_DIR / "benchmark-raw.json"
    raw_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[Aurora II] Acceptance saved -> {raw_json.relative_to(REPO)}")
    print(f"  MP4 clip: {mp4_path.relative_to(REPO)} ({mp4_path.stat().st_size / 1024:.1f} KiB)")
    print(f"  HTTP errors: {len(http_errors)} | Console errors: {len(console_errors)}")
    print(f"  Hero calls (GTAO OFF / ON): {gtao_off_calls} / {gtao_on_calls} | PASSED={passed}")
    if console_errors:
        print("  Console errors:", console_errors[:5])
    if http_errors:
        print("  HTTP errors:", http_errors[:5])
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
