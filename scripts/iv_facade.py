"""Match the 40 native layer indices in all three streaming tiers."""
from pathlib import Path
from struct import unpack
import gzip

ROOT = Path(__file__).resolve().parents[1] / 'assets/iv-surfaces'


def apply(site, replace):
    shader = (site / 'assets/NativeMaterialRegistry-BNnbpXf7.js').read_text()
    for method in ('front', 'lean', 'crisp'):
        assert shader.count('__own?.' + method + '(') == 2, method
    for size in (384, 512, 768):
        suffix = '' if size == 768 else '-' + str(size)
        p = ROOT / ('facade-library' + suffix + '.bin.gz')
        with gzip.open(p) as f:
            assert unpack('<6I', f.read(24)) == (1178682162, size, size // 2, 40, size**2 * 160, size**2 * 40)
        replace('city/textures/' + p.name, p.read_bytes())
    grounds = sorted(ROOT.glob('g-*.webp'))
    assert len(grounds) == 15
    for p in grounds:
        for prefix in ('', 'lite/'):
            key = prefix + p.name
            if key == "lite/g-concrete.webp":  # Only full-size concrete is indexed.
                continue
            replace('city/textures/' + key, (ROOT / key).read_bytes())
    skin = (ROOT / 'skin.bin.gz').read_bytes()
    assert len(gzip.decompress(skin)) == 384**2 * 4 * 8
    (site / '__own/skin.bin.gz').write_bytes(skin)
    start = site / '__own/start.mjs'
    src = start.read_text()
    assert src.count('{unseen: false}') == 1
    start.write_text(src.replace('{unseen: false}', """{unseen: false,
  look: new URLSearchParams(location.search).get('fronts') === '0' ? null : 'lived'}"""))
