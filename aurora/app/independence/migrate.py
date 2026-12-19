"""One-time importer. Input is a clean checkout of the author's 7029620 fleet."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
rev = "7029620622b9cfbdc8774f01a8b047dd92f2871e"
assert (
    subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    == rev
)
src = root / "haikou-online/fleet/heritage"
out = Path(__file__).parent / "library"
index = dict(
    schema="hn.library/1",
    version="1.0.0",
    license="LicenseRef-Hainan-Project",
    source=rev,
    units="m",
    up="+Y",
    forward="-Z",
    right="+X",
    measured=False,
    assets={},
)


def asset(category, key):
    dest = out / category / key
    dest.mkdir(exist_ok=True, parents=True)

    def copy(path):
        res = dest / path.name
        shutil.copyfile(path, res)
        return res.relative_to(out).as_posix()

    path = src / ("models" if category == "fleet" else "street") / key
    data = dict(
        category="vehicle" if category == "fleet" else "prop",
        blend=copy(path / (key + ".blend")),
    )
    if category == "street" or key in {
        "taxi",
        "family",
        "shuttle",
        "scooter",
        "delivery",
        "haifu",
    }:
        data["auroraNotice"] = (
            "MIT (Aurora II ledger, existing meshopt or street GLB only)"
        )
    index["assets"][category + "_" + key] = data
    return data, path, copy


for file in sorted(src.glob("models/*/vehicle.json")):
    k = file.parent.name
    rec, path, copy = asset("fleet", k)
    d = json.loads(file.read_text())
    col = d["collision"]
    discs = col.get("circlesXZ") or [[0, -f, r] for f, r in col.get("circles", [])]
    if not discs:
        discs = [[0, z, col["radius"]] for z in [*col["axlesZ"], 0]]
    rec.update(
        {key: d[key] for key in ("title", "traffic", "bounds", "anchors", "pivots")}
    )
    rec.update(
        rig=d.get("rig", k),
        collision=dict(circlesXZ=discs, massKg=col.get("mass")),
        wheelRadius=d.get("driver", {}).get("wheelRadius", 0.19),
        lods=[],
    )
    for level, l in enumerate(d["lod"]):
        rec["lods"].append(
            dict(
                distance=[0, 32, 90][level],
                triangles=l["triangles"],
                url=copy(path / l["transport"]["file"]),
                plain=copy(path / l["file"]),
            )
        )
for k, d in json.loads((src / "street/catalog.json").read_text()).items():
    rec, path, copy = asset("street", k)
    rec.update(bounds=d["bounds"], anchors=d["anchors"], url=copy(path / (k + ".glb")))
assert len(index["assets"]) == 18
(out / "catalog.json").write_text(
    json.dumps(index, ensure_ascii=False, indent=2) + "\n"
)
