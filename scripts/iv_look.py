"""LUMEN: the twenty remaining walls and roofs, brighter noon walls, lane arrows, one clock per crossing, countdowns, worn road paint; and a switch between three looks (?fronts=0 the original, ?fronts=A, nothing = B)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1] / 'assets/iv-look'
sys.path.insert(0, str(ROOT))
import put_site as L  # noqa: E402

WALLS = ('res-warm res-grey res-old village office-blue office-band office-green stone industrial shop roof qilou selfbuilt barewall school hospital factory oldbrick rooftile steel').split()


def keep(site):
    """The pictures the game came with, read before anything takes their place."""
    base = site / 'city/textures'
    names = ['facade-library.bin.gz', 'facade-library-512.bin.gz', 'facade-library-384.bin.gz']
    names += [f'{w}{e}' for w in WALLS for e in ('.webp', '-n.webp')]
    names += [f.relative_to(base).as_posix() for f in base.glob('g-*.webp')]
    return {k: (base / k).read_bytes() for k in names}


def pictures(assets, replace):
    n = L.pictures(ROOT / 'lived', assets, replace)
    assert n == 60, n


def programs(site, kept):
    L.programs(site, ROOT / 'src', ROOT / 'patch.json', ROOT / 'start.public.mjs')
    L.beside(site, 'original', kept)
    clean = ROOT / 'clean'
    if clean.is_dir():
        L.beside(site, 'clean', L.folder(clean))
