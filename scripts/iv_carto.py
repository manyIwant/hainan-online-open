"""Compose with the pinned Cartography I bridge, before worker rebundling."""
from pathlib import Path


def edit(file, anchor, value):
    source = file.read_text()
    if source.count(anchor) != 1:
        raise ValueError(f"Unexpected map contract in {file.name}: {anchor}")
    file.write_text(source.replace(anchor, value))


def apply(site: Path):
    bridge = site / "cartography/boot.mjs"
    sdk = site / "cartography/interface.mjs"
    # Host deduplicates by lowercase title, which collapses separate branches.
    # Use source ID only for Cartography. Preserve CIVITAS and home behavior.
    edit(site / "assets/GameUI-46ua2qt_.js",
         "const o=n.name.trim().toLowerCase();a.has(o)||this.dynamicById.has(n.id)",
         "const o=n.cartography?.id?n.id:n.name.trim().toLowerCase();a.has(o)||this.dynamicById.has(n.id)")
    edit(sdk, "const rows = api.searchPlaces(q.trim(), {",
         "const rows = globalThis.__ivCarto?.nearby(api,q,x,z,limit) ?? api.searchPlaces(q.trim(), {")
    edit(bridge, "await installExtras(api, bridge, H);",
         "await installExtras(api, bridge, H);\n        globalThis.__ivCarto?.install(map.browser);")
    # The viewport counter must not overwrite the browser's filtered counts.
    edit(bridge, "if (map.opened) {\n        try {", "if (map.opened && !browser.filtering) {\n        try {")
    # Cached route choices supersede an outstanding detail lookup too.
    edit(sdk, "if (approachCache.has(cityId)) {", "if (approachCache.has(cityId)) {\n        navSeq++;")
