#!/usr/bin/env python3
"""Hainan Online · Project Aurora II (SUBSTANCE) — Automated Architecture, Isolation, GLB & Multi-Tile World Tests."""
from __future__ import annotations

import json
import hashlib
import pathlib
import struct
import subprocess
import unittest

AURORA = pathlib.Path(__file__).resolve().parents[1]


class AuroraIIArchitectureTests(unittest.TestCase):
    def test_zero_legacy_coupling_in_aurora_runtime(self):
        """Aurora engine, app, and server must NEVER import or reference research/nanning-online."""
        forbidden = ["nanning-online", "nanning_online", "research/nanning", "runtime-session"]
        checked = 0
        for sub in ("engine", "app", "tools"):
            for p in (AURORA / sub).rglob("*"):
                if p.is_file() and p.suffix in (".js", ".mjs", ".html", ".css", ".json"):
                    txt = p.read_text(encoding="utf-8", errors="ignore").lower()
                    checked += 1
                    for bad in forbidden:
                        self.assertNotIn(bad, txt, f"Forbidden legacy coupling `{bad}` in {p}")
        self.assertGreaterEqual(checked, 14)

    def test_rebuilt_hero_and_codex_fleet_glbs_valid_gltf2(self):
        """All rebuilt Aurora II GLBs and integrated Codex Blender fleet/street GLBs must be valid glTF 2.0 binaries."""
        manifest = json.loads((AURORA / "assets/glb/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "aurora-asset-manifest-v2")
        self.assertGreaterEqual(manifest["assets"]["haikou_clock_tower"]["triangles"], 10000)
        self.assertGreaterEqual(manifest["assets"]["coconut_palm_lod0"]["triangles"], 4000)
        self.assertGreaterEqual(manifest["assets"]["banyan_tree_lod0"]["triangles"], 4000)
        self.assertGreaterEqual(manifest["assets"]["street_lamp_classic"]["triangles"], 1000)

        all_glbs = list((AURORA / "assets/glb").glob("*.glb")) + list((AURORA / "assets/fleet").rglob("*.glb"))
        self.assertGreaterEqual(len(all_glbs), 25, "Expected 6 Aurora II GLBs + 23 Codex fleet/street GLBs")
        for glb_path in all_glbs:
            raw = glb_path.read_bytes()
            self.assertGreater(len(raw), 512, f"GLB too small / LFS pointer? {glb_path}")
            magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
            self.assertEqual(magic, b"glTF", f"Bad glTF magic in {glb_path}")
            self.assertEqual(version, 2)
            self.assertEqual(total_len, len(raw))
            json_len, json_type = struct.unpack_from("<II", raw, 12)
            self.assertEqual(json_type, 0x4E4F534A)
            doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
            self.assertEqual(doc["asset"]["version"], "2.0")
            self.assertGreater(len(doc.get("meshes", [])), 0)

    def test_r3_landmarks_and_original_motor_assets(self):
        icons = AURORA / "assets/icons-r3"
        manifest = json.loads((icons / "manifest.json").read_text())
        self.assertEqual(len(manifest["icons"]), 3)
        self.assertEqual(sum(len(i["shots"]) for i in manifest["icons"]), 26)
        for icon in manifest["icons"]:
            for k in ("geometry", "farGeometry", "collision"):
                asset = icon[k]
                self.assertEqual(hashlib.sha256((icons / asset["path"]).read_bytes()).hexdigest(), asset["sha256"])
        motor = AURORA / "assets/motor"
        catalog = json.loads((motor / "catalog.runtime.json").read_text())
        self.assertEqual(len(catalog["assets"]), 12)
        models = list(motor.rglob("*.glb"))
        self.assertEqual(len(models), 36)
        for f in models:
            raw = f.read_bytes()
            self.assertEqual(raw[:4], b"glTF")
            n = struct.unpack_from("<I", raw, 12)[0]
            doc = json.loads(raw[20:20+n])
            self.assertFalse(doc.get("animations"), str(f))
            self.assertFalse(doc.get("images"), str(f))

    def test_authorized_environment_policy(self):
        vendor = AURORA / "engine/vendor/authorized-environment"
        manifest = json.loads((vendor / "provenance.json").read_text())
        self.assertEqual(hashlib.sha256((vendor / "weather-transition.js").read_bytes()).hexdigest(), manifest["modules"][0]["sha256"])
        script = """
        import assert from 'node:assert/strict';
        import {AuthorizedWeather,policy,solarAngles} from './aurora/engine/core/authorizedWeather.js';
        const w = new AuthorizedWeather(12.75,()=>0);
        assert.equal(policy.daySeconds,1200);
        assert.equal(policy.transitionSeconds,110);
        w.select('rain');
        assert.equal(w.update(25,{automatic:false}).rain,0);
        const partial=w.update(30,{automatic:false}).rain;
        assert(partial>0&&partial<.7);
        assert.equal(w.update(55,{automatic:false}).rain,.7);
        w.select('clear');
        assert.equal(w.update(110,{automatic:false}).rain,0);
        const hours=w.state().hours;
        assert(Math.abs(w.update(1,{automatic:false}).hours-hours-.02)<1e-9);
        assert(solarAngles(12.75).elevation>60);
        assert(solarAngles(0).elevation<0);
        """
        subprocess.check_call(["node","--input-type=module","-e",script],cwd=AURORA.parent)

    def test_native_lumen_source_and_photometry(self):
        vendor = AURORA / "engine/vendor/native-lumen"
        manifest = json.loads((vendor / "provenance.json").read_text())
        for f in manifest["files"]:
            self.assertEqual(hashlib.sha256((vendor / f["file"]).read_bytes()).hexdigest(), f["sha256"])
        script = """
        import assert from 'node:assert/strict';
        import {skyBodies} from './aurora/engine/vendor/native-lumen/solar.js';
        import {lightState,exposureFromLux} from './aurora/engine/vendor/native-lumen/physicalSky.js';
        const {sun,moon}=skyBodies({year:2026,month:12,day:19},12.5);
        const args={sunDir:sun.dir,moonDir:moon.dir,moonIllum:moon.illumination,cloudCover:.4,haze:2.1};
        const clear=lightState({...args,rain:0}),wet=lightState({...args,rain:.7});
        assert(sun.elevation>40 && sun.elevation<55);
        assert(clear.sunLux>wet.sunLux && wet.sunLux>0);
        assert(Number.isFinite(exposureFromLux(wet.keyLux).exposure));
        """
        subprocess.check_call(["node","--input-type=module","-e",script],cwd=AURORA.parent)

    def test_multi_tile_1km_world_manifest_and_tiles(self):
        """Verify 1.05 km² (4×4×256m) multi-tile Haikou world extracted directly from Dot GIS database."""
        world_p = AURORA / "assets/scenes/haikou-1km/world.aurora.json"
        self.assertTrue(world_p.is_file())
        world = json.loads(world_p.read_text(encoding="utf-8"))
        self.assertEqual(world["schema"], "aurora-city-v2")
        self.assertEqual(len(world["tiles"]), 16)
        self.assertGreaterEqual(world["tileGrid"]["totalAreaKm2"], 1.0)
        self.assertGreaterEqual(world["totals"]["buildings"], 800)
        self.assertGreaterEqual(world["totals"]["qilouArcades"], 300)
        self.assertGreaterEqual(world["totals"]["vehicles"], 80)
        self.assertIn("fleet_taxi", world["assets"])
        self.assertIn("fleet_shuttle", world["assets"])
        self.assertIn("street_shelter", world["assets"])

        for tmeta in world["tiles"]:
            tp = AURORA / tmeta["url"].lstrip("/")
            self.assertTrue(tp.is_file(), f"Missing tile file {tp}")
            tdata = json.loads(tp.read_text(encoding="utf-8"))
            self.assertEqual(tdata["schema"], "aurora-city-tile-v2")
            self.assertEqual(len(tdata["terrain"]["heights"]), tdata["terrain"]["nx"] * tdata["terrain"]["nz"])

    def test_tsl_webgpu_node_materials_compile_in_node(self):
        """Verify Three.js r172 TSL NodeMaterial graph compilation cleanly in Node."""
        out = subprocess.check_output(
            [
                "node",
                "-e",
                "import('./aurora/engine/materials/tslMaterials.js').then(m => m.runTslCompatibilityCheck()).then(r => console.log(JSON.stringify(r)))",
            ],
            cwd=AURORA.parent,
            text=True,
        ).strip()
        res = json.loads(out)
        self.assertTrue(res["moduleImportable"], res)
        self.assertEqual(len(res["materialsBuilt"]), 4, res)
        self.assertEqual(res["errors"], [], res)

    def test_required_docs_present(self):
        for rel in (
            "docs/visual-style-guide.md",
            "docs/benchmark-report.md",
            "docs/architecture-migration.md",
            "spec/aurora-city-v1.md",
            "spec/aurora-city-v1.schema.json",
        ):
            self.assertTrue((AURORA / rel).is_file(), f"Missing {rel}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
