"""Composite Cycles multicam renders into a crisp 3x3 labeled contact board,
and optionally create Three.js vs Cycles comparison boards.

Usage:
  node landmarks-regenesis/pipeline/make_sheets.mjs \
    --manifest 01_century_bridge/renders/cycles/renders_manifest.json \
    --out 01_century_bridge/renders/cycles/multicam_board.jpg
"""
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const sharp = require(path.resolve(path.dirname(new URL(import.meta.url).pathname), '../tools/node_modules/sharp'));

function arg(name, fallback = null) {
  const idx = process.argv.indexOf(`--${name}`);
  return idx >= 0 && idx + 1 < process.argv.length ? process.argv[idx + 1] : fallback;
}

function escapeXml(s) {
  return String(s).replace(/[<>&'"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&apos;', '"': '&quot;' }[c]));
}

async function makeLabelBar(text, subtext, w, h) {
  const svg = `<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">
    <rect x="0" y="0" width="${w}" height="${h}" fill="rgba(14,18,22,0.82)"/>
    <text x="16" y="${Math.round(h * 0.48)}" font-family="PingFang SC, Helvetica Neue, Arial, sans-serif" font-size="20" font-weight="600" fill="#f3f4f6">${escapeXml(text)}</text>
    <text x="16" y="${Math.round(h * 0.82)}" font-family="SF Mono, Menlo, monospace" font-size="13" fill="#9ca3af">${escapeXml(subtext)}</text>
  </svg>`;
  return sharp(Buffer.from(svg)).png().toBuffer();
}

async function buildGrid(items, outPath, cols = 3, tileW = 960, tileH = 540, title = '') {
  const pad = 16;
  const labelH = 56;
  const headerH = title ? 72 : 0;
  const rows = Math.ceil(items.length / cols);
  const canvasW = cols * tileW + (cols + 1) * pad;
  const canvasH = headerH + rows * (tileH + labelH) + (rows + 1) * pad;

  const composites = [];
  if (title) {
    const hdrSvg = `<svg width="${canvasW}" height="${headerH}" xmlns="http://www.w3.org/2000/svg">
      <rect x="0" y="0" width="${canvasW}" height="${headerH}" fill="#0c1015"/>
      <text x="${pad}" y="46" font-family="PingFang SC, Helvetica Neue, Arial, sans-serif" font-size="28" font-weight="700" fill="#f8fafc">${escapeXml(title)}</text>
    </svg>`;
    composites.push({ input: Buffer.from(hdrSvg), left: 0, top: 0 });
  }

  for (let i = 0; i < items.length; i++) {
    const item = items[i];
    const col = i % cols;
    const row = Math.floor(i / cols);
    const left = pad + col * (tileW + pad);
    const top = headerH + pad + row * (tileH + labelH + pad);
    if (!fs.existsSync(item.absPath)) continue;
    const resized = await sharp(item.absPath).resize(tileW, tileH, { fit: 'cover' }).png().toBuffer();
    const label = await makeLabelBar(item.label, item.subtext || '', tileW, labelH);
    composites.push({ input: resized, left, top });
    composites.push({ input: label, left, top: top + tileH });
  }

  fs.mkdirSync(path.dirname(path.resolve(outPath)), { recursive: true });
  await sharp({
    create: { width: canvasW, height: canvasH, channels: 4, background: { r: 12, g: 16, b: 21, alpha: 1 } },
  })
    .composite(composites)
    .jpeg({ quality: 92 })
    .toFile(outPath);
  console.log(`[sheets] wrote ${outPath} (${canvasW}x${canvasH}, ${items.length} tiles)`);
}

async function main() {
  const mode = arg('mode', 'grid');
  if (mode === 'grid') {
    const manifestPath = arg('manifest');
    const outPath = arg('out');
    const title = arg('title', 'PROJECT REGENESIS · MULTI-CAMERA CYCLES QA');
    const cols = parseInt(arg('cols', '3'), 10);
    const dir = path.dirname(path.resolve(manifestPath));
    const entries = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    const items = entries.slice(0, 12).map((e) => ({
      absPath: path.join(dir, e.file),
      label: e.label || e.id,
      subtext: `${e.id} | ${e.lens || 28}mm | ${e.lighting || 'morning'} | ${e.render_sec ?? '-'}s`,
    }));
    await buildGrid(items, outPath, cols, 960, 540, title);
  } else if (mode === 'pair') {
    const leftImg = arg('left');
    const rightImg = arg('right');
    const leftLabel = arg('left-label', 'Blender Cycles (Metal GPU)');
    const rightLabel = arg('right-label', 'Three.js 0.172 (WebGL)');
    const outPath = arg('out');
    const title = arg('title', 'CYCLES vs THREE.JS REAL-TIME CHECK');
    await buildGrid(
      [
        { absPath: path.resolve(leftImg), label: leftLabel, subtext: path.basename(leftImg) },
        { absPath: path.resolve(rightImg), label: rightLabel, subtext: path.basename(rightImg) },
      ],
      outPath,
      2,
      960,
      540,
      title
    );
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
