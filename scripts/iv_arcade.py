"""Resolve the detailed arcade style to the legacy facade slot at mesh creation only."""
import json
from pathlib import Path


def apply(site: Path):
    materials = json.loads((site / 'city/textures/textures.json').read_text())['facades']
    assert len(materials) == 20 and materials[11]['name'] == 'qilou'
    # Both worker builds dispatch the tagged arcade record to the *legacy*
    # generator. The extended style ID (33) is not an index in that table.
    # Keep record IDs, rings, heights, shop flags and arcade edge selection intact.
    for name in ('tile.worker-CLVxuCzz.js', 'rebuild.worker-cHpRAae2.js'):
        path = site / 'assets' / name
        src = path.read_text()
        anchor = 'let c=t.cls;const h=r+i,f=l>>16&15,u=c===go.self'
        assert '33,"qilou-detailed"' in src and 'go={qilou:11,' in src
        assert src.count(anchor) == 1
        path.write_text(src.replace(anchor, anchor.replace('c=t.cls;', 'c=t.cls===33?go.qilou:t.cls;')))
