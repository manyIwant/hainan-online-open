"""Check packaged payload without loading a source project."""

import json
from pathlib import Path

base = Path(__file__).parent / "library"
data = json.loads((base / "catalog.json").read_text())
records = {**data["assets"], **json.loads((base / "additions.json").read_text())}
assert len(records) == 26
assert data["license"] == "LicenseRef-Hainan-Project"
assert not any(
    x in json.dumps(records) for x in ['"slot"', "nativeSlot", "runtime-session"]
)


def glb(file):
    raw = (base / file).read_bytes()
    assert raw[:4] == b"glTF" and len(raw) == int.from_bytes(raw[8:12], "little")
    d = json.loads(raw[20 : 20 + int.from_bytes(raw[12:16], "little")])
    assert not any("uri" in r for k in ("buffers", "images") for r in d.get(k, []))
    return d


rig = None
for key, r in records.items():
    assert (base / r["blend"]).stat().st_size > 10000
    if "lods" in r:
        assert [l["distance"] for l in r["lods"]] == [0, 32, 90]
        assert r["anchors"]["Seat"] and r["collision"]["circlesXZ"]
        for l in r["lods"]:
            for variant in ["plain", "url"]:
                d = glb(l[variant])
                assert ("EXT_meshopt_compression" in d.get("extensionsUsed", [])) == (
                    variant == "url"
                )
                assert "Wheel0" in [n.get("name") for n in d["nodes"]]
        if "side_wheel" in r["pivots"]:
            assert r["pivots"]["side_wheel"][0] > 1 and not r["traffic"]
            assert max(p[0] for p in r["collision"]["circlesXZ"]) > 1
    else:
        d = glb(r["url"])
        if r["category"] == "person":
            names = [d["nodes"][j]["name"] for j in d["skins"][0]["joints"]]
            assert len(names) == 15 and (not rig or rig == names)
            rig = names
            assert all(
                {"JOINTS_0", "WEIGHTS_0"} <= p["attributes"].keys()
                for m in d["meshes"]
                for p in m["primitives"]
            )
assert len(list(base.glob("fleet/*/*.glb"))) == 78
assert len(list(base.rglob("*.glb"))) == 91
print("PASS 13 vehicles / 78 GLBs, 10 props, 3 skinned adults, 15 common bones")
