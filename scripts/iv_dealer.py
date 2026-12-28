"""Add the vehicle pick-up step to the first day: a roadside shop near Wangqiao, one of the unlocked local vehicles, saved on this device."""
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parents[1] / 'pages/dealer'


def apply(site: Path):
    for name in ('fleet.js', 'shop.js'):
        shutil.copyfile(HERE / name, site / 'firstday/client' / name)
    for f in HERE.glob('dealer*'):
        shutil.copyfile(f, site / 'firstday/assets' / f.name)
    for name, rows in json.loads((HERE / 'edits.json').read_text()).items():
        path = site / name
        src = path.read_text()
        for old, new in rows:
            if src.count(old) != 1:
                raise ValueError(f'Dealer: unexpected host in {name}: {old[:60]}')
            src = src.replace(old, new)
        path.write_text(src)
