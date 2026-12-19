"""Read-only source inventory executed by the Blender MCP instance."""
import json
from pathlib import Path

import bpy

root = Path(__file__).parent
assets = {}
for file in sorted((root / "library").rglob("*.blend")):
    if str(file) == bpy.data.filepath:
        assets[file.stem] = {k: len(getattr(bpy.data, k)) for k in ("meshes", "objects", "materials", "armatures")}
        assert assets[file.stem]["meshes"] and assets[file.stem]["materials"]
        continue
    with bpy.data.libraries.load(str(file), link=False) as (source, unused):
        values = {k: len(getattr(source, k)) for k in ("meshes", "objects", "materials", "armatures")}
        assert values["meshes"] and values["materials"]
        if file.parent.parent.name == "adult":
            assert values["armatures"] == 1
        assets[file.stem] = values
assert len(assets) == 26
result = {"blender": bpy.app.version_string, "assets": assets}
