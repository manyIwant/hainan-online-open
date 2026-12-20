"""Audit one or more compiled 8815 tile JSON files with Genesis constraints.

The command is deliberately offline.  It never reads an external service and
never changes an input tile.  Use ``--repair`` to emit a repaired copy of the
selected generated tree triples and a machine-readable proof.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from typing import Iterable

try:
    from .spatial import SpatialWorld, report, repair, tile_world
except ImportError:  # pragma: no cover - direct local invocation
    from spatial import SpatialWorld, report, repair, tile_world


def read_tile(path: Path) -> dict:
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    value = json.loads(raw)
    if not isinstance(value, dict) or not isinstance(value.get("t", []), list):
        raise ValueError(f"not an 8815 tile object: {path}")
    return value


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")) + "\n")


def audit(paths: Iterable[Path], repair_output: Path | None = None,
          generated_start: int = 0, max_shift_m: float = 8.0) -> dict:
    worlds = []
    rows = []
    for path in paths:
        tile = read_tile(path)
        world = tile_world(tile, generated_tree_indices=range(generated_start, len(tile["t"]) // 3))
        rows.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "tile": f"{tile['ix']}_{tile['iz']}", "report": report(world)})
        worlds.extend(world.features)
        if repair_output is not None:
            repaired, proof = repair(world, max_shift_m=max_shift_m)
            rows[-1]["repair"] = proof
            # The audit copy contains a report and proof.  The native tile is
            # intentionally left untouched unless the caller explicitly asks
            # for a separate tree-only JSON artifact.
            rows[-1]["repairedFeatureCount"] = len(repaired.features)
    combined = report(SpatialWorld(worlds)) if worlds else {
        "schema": "hainan.spatial-constraints.v1", "featureCount": 0,
        "counts": {}, "conflictCount": 0, "errors": 0, "warnings": 0, "conflicts": []}
    result = {"schema": "hainan.spatial-audit.v1", "tiles": rows, "combined": combined}
    if repair_output is not None:
        write_json(repair_output, result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tiles", nargs="+", type=Path)
    parser.add_argument("--repair", type=Path, metavar="REPORT.json",
                        help="write a repair proof report, without modifying tiles")
    parser.add_argument("--generated-start", type=int, default=0,
                        help="first tree index eligible for repair in each tile")
    parser.add_argument("--max-shift-m", type=float, default=8.0)
    args = parser.parse_args(argv)
    result = audit(args.tiles, args.repair, args.generated_start, args.max_shift_m)
    if args.repair is None:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(json.dumps({"report": str(args.repair), "conflicts": result["combined"]["conflictCount"]},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
