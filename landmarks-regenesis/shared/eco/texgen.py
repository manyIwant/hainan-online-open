"""Procedural, tileable textures (numpy -> PNG). Entirely original; no photo sources."""
import numpy as np
try:
    from PIL import Image
except ImportError:
    Image = None

def fbm(h, w, beta=2.0, seed=0, aniso=(1.0, 1.0)):
    """Tileable 1/f^beta noise via FFT, normalized to 0..1. aniso stretches frequencies (fx,fy)."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None] * aniso[1]; fx = np.fft.fftfreq(w)[None, :] * aniso[0]
    f = np.sqrt(fx ** 2 + fy ** 2); f[0, 0] = 1
    spec = (rng.normal(size=(h, w)) + 1j * rng.normal(size=(h, w))) / f ** (beta / 2)
    spec[0, 0] = 0
    n = np.real(np.fft.ifft2(spec)); n = (n - n.min()) / (n.max() - n.min())
    return n

def save(arr, path, mode='RGB'):
    a = np.clip(arr, 0, 1)
    if Image is not None:
        Image.fromarray((a * 255 + 0.5).astype(np.uint8), mode).save(path)
        return
    import bpy
    h, w = a.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = a[::-1, :, :3]
    im = bpy.data.images.new(name='_texgen_tmp', width=w, height=h, alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)

def lerp(a, b, t): return a + (b - a) * t[..., None]

def bark_coconut(path_c, path_h, H=1024, W=512, seed=1):
    # tile = 1.0 m tall x circumference; rings every ~9 cm with irregular spacing
    v = np.linspace(0, 1, H, endpoint=False)[:, None]; u = np.linspace(0, 1, W, endpoint=False)[None, :]
    n1 = fbm(H, W, 2.2, seed); n2 = fbm(H, W, 1.6, seed + 1, aniso=(0.25, 3.0))  # vertical streaks
    warp = (fbm(H, W, 2.6, seed + 2) - 0.5) * 0.025
    phase = (v + warp) * 11.0
    ring = np.abs(np.sin(np.pi * phase)) ** 0.18  # deep narrow grooves
    groove = 1 - (1 - ring) * (0.7 + 0.3 * n1)
    fiss = np.clip((n2 - 0.62) * 4, 0, 1)
    h = np.clip(groove * 0.85 + 0.15 - fiss * 0.25 + (n1 - 0.5) * 0.15, 0, 1)
    base = np.array([0.42, 0.39, 0.35]); dark = np.array([0.20, 0.18, 0.16]); pale = np.array([0.60, 0.58, 0.54])
    c = lerp(dark, base, h); c = lerp(c, pale, np.clip((n1 - 0.6) * 2.5, 0, 1) * 0.6)
    lich = np.clip((fbm(H, W, 1.2, seed + 3) - 0.78) * 6, 0, 1)
    c = lerp(c, np.array([0.70, 0.71, 0.66]), lich * 0.5)
    save(c, path_c); save(np.repeat(h[..., None], 3, -1), path_h)

def bark_royal(path_c, path_h, H=1024, W=512, seed=11):
    v = np.linspace(0, 1, H, endpoint=False)[:, None]
    n1 = fbm(H, W, 2.0, seed); n2 = fbm(H, W, 1.4, seed + 1, aniso=(0.3, 2.0))
    warp = (fbm(H, W, 2.6, seed + 2) - 0.5) * 0.01
    ring = np.abs(np.sin(np.pi * (v + warp) * 14)) ** 0.08
    h = np.clip(ring * 0.9 + 0.1 + (n1 - 0.5) * 0.08, 0, 1)
    base = np.array([0.66, 0.65, 0.62]); dark = np.array([0.44, 0.43, 0.41])
    c = lerp(dark, base, h * 0.6 + 0.4 * n1)
    stain = np.clip((n2 - 0.55) * 3, 0, 1)
    c = lerp(c, np.array([0.47, 0.48, 0.44]), stain * 0.45)
    save(c, path_c); save(np.repeat(h[..., None], 3, -1), path_h)

def bark_terminalia(path_c, path_h, H=512, W=512, seed=21):
    n1 = fbm(H, W, 2.4, seed); n2 = fbm(H, W, 1.8, seed + 1, aniso=(1.0, 0.5))
    patch = np.clip((n2 - 0.45) * 3, 0, 1)
    base = np.array([0.67, 0.66, 0.62]); dark = np.array([0.43, 0.42, 0.39])
    c = lerp(base, dark, patch * 0.7); c = c * (0.9 + 0.2 * n1[..., None])
    rng = np.random.default_rng(seed)
    h = 0.6 + (n1 - 0.5) * 0.2
    for _ in range(900):  # lenticels: short horizontal dashes
        y, x = rng.integers(0, H), rng.integers(0, W); L = rng.integers(3, 9)
        xs = (np.arange(x, x + L) % W); c[y, xs] = c[y, xs] * 0.7 + np.array([0.45, 0.36, 0.28]) * 0.3; h[y, xs] += 0.25
    save(c, path_c); save(np.repeat(np.clip(h, 0, 1)[..., None], 3, -1), path_h)

def bark_banyan(path_c, path_h, H=1024, W=512, seed=31):
    n1 = fbm(H, W, 2.2, seed); n2 = fbm(H, W, 1.5, seed + 1, aniso=(0.2, 4.0))
    stri = np.clip((n2 - 0.5) * 2.5 + 0.5, 0, 1)
    h = np.clip(stri * 0.6 + n1 * 0.4, 0, 1)
    base = np.array([0.46, 0.44, 0.40]); dark = np.array([0.24, 0.22, 0.20]); pale = np.array([0.63, 0.62, 0.58])
    c = lerp(dark, base, h); c = lerp(c, pale, np.clip((fbm(H, W, 1.3, seed + 2) - 0.55) * 2.5, 0, 1) * 0.55)
    rng = np.random.default_rng(seed)
    for _ in range(1500):
        y, x = rng.integers(0, H), rng.integers(0, W)
        c[y, x:(x + 2) % W or None] *= 0.75
    save(c, path_c); save(np.repeat(h[..., None], 3, -1), path_h)

def leaf_detail(path, H=512, W=256, veins=9, angle=0.55, seed=41, midrib=0.10, vein=0.06, sheen=0.0):
    """Grayscale multiplier (~1.0 mean) with midrib + lateral veins; u across (0..1, midrib at .5), v along."""
    u = np.linspace(0, 1, W)[None, :]; v = np.linspace(0, 1, H)[:, None]
    du = np.abs(u - 0.5)
    m = np.exp(-(du / 0.012) ** 2) * midrib
    lat = np.abs(np.sin(np.pi * (v * veins - du * angle * veins * 2)))
    lat = (lat ** 18) * vein * (1 - du * 1.4)
    n = fbm(H, W, 2.0, seed)
    g = 0.92 + m + lat + (n - 0.5) * 0.10
    save(np.repeat(np.clip(g / 1.2, 0, 1)[..., None], 3, -1), path)

def frond_leaflet(path, H=512, W=64, seed=51):
    """Palm leaflet: parallel veins along length, brighter midrib."""
    u = np.linspace(0, 1, W)[None, :]; v = np.linspace(0, 1, H)[:, None]
    par = 0.96 + 0.04 * np.abs(np.sin(np.pi * u * 9)) ** 6
    m = np.exp(-((u - 0.5) / 0.04) ** 2) * 0.12
    n = fbm(H, W, 1.6, seed, aniso=(1.0, 0.15))
    g = par + m + (n - 0.5) * 0.08
    save(np.repeat(np.clip(g / 1.2, 0, 1)[..., None], 3, -1), path)

if __name__ == '__main__':
    import sys, os
    d = sys.argv[1]; os.makedirs(d, exist_ok=True)
    bark_coconut(f'{d}/bark_coconut_c.png', f'{d}/bark_coconut_h.png')
    bark_royal(f'{d}/bark_royal_c.png', f'{d}/bark_royal_h.png')
    bark_terminalia(f'{d}/bark_terminalia_c.png', f'{d}/bark_terminalia_h.png')
    bark_banyan(f'{d}/bark_banyan_c.png', f'{d}/bark_banyan_h.png')
    leaf_detail(f'{d}/leaf_terminalia.png', veins=6, angle=0.45, seed=42)
    leaf_detail(f'{d}/leaf_banyan.png', veins=8, angle=0.35, seed=43, vein=0.04)
    frond_leaflet(f'{d}/leaflet_palm.png')
    print('textures ok')
