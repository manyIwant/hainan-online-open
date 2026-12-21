/**
 * Headless Playwright WebGL verification for Three.js 0.172 landmark GLBs.
 * Starts a local HTTP server rooted at `landmarks-regenesis/`, loads viewer.html,
 * verifies 0 JS/WebGL errors, checks LOD0/1/2 loading, captures preset views,
 * and writes threejs_verify_report.json.
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('/Users/a11/manyiwant/node_modules/playwright');

function arg(name, fallback = '') {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.wasm': 'application/wasm',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
};

function startServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const fullPath = path.join(rootDir, urlPath === '/' ? 'pipeline/threejs_verify/viewer.html' : urlPath);
      if (!fullPath.startsWith(rootDir) || !fs.existsSync(fullPath) || fs.statSync(fullPath).isDirectory()) {
        res.writeHead(404); res.end('Not found'); return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, port: server.address().port }));
  });
}

async function main() {
  const rootDir = path.resolve(arg('root', path.join(path.dirname(new URL(import.meta.url).pathname), '../..')));
  const modelRel = arg('model');
  const camerasRel = arg('cameras');
  const outdir = path.resolve(arg('outdir'));
  const shotFilter = arg('shots', '').split(',').map((s) => s.trim()).filter(Boolean);
  const lodChecks = arg('lod-checks', '').split(',').map((s) => s.trim()).filter(Boolean);

  fs.mkdirSync(outdir, { recursive: true });
  const { server, port } = await startServer(rootDir);
  const url = `http://127.0.0.1:${port}/pipeline/threejs_verify/viewer.html?model=${encodeURIComponent(modelRel)}&cameras=${encodeURIComponent(camerasRel)}`;

  const consoleErrors = [];
  const pageErrors = [];
  const browser = await chromium.launch({
    headless: true,
    args: [
      '--use-gl=angle',
      '--use-angle=metal',
      '--enable-unsafe-swiftshader',
      '--ignore-gpu-blocklist',
      '--no-sandbox',
    ],
  });

  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => pageErrors.push(String(err)));

    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForFunction(() => window.__REGENESIS__ && (window.__REGENESIS__.ready || window.__REGENESIS__.error), { timeout: 60000 });

    const initErr = await page.evaluate(() => window.__REGENESIS__.error);
    if (initErr) throw new Error(`Viewer init error: ${initErr}`);

    const availableShots = await page.evaluate(() => window.__REGENESIS__.shots);
    const chosen = shotFilter.length ? shotFilter.filter((s) => availableShots.includes(s)) : availableShots.slice(0, 6);
    const shotResults = [];
    for (const sid of chosen) {
      const stats = await page.evaluate((id) => window.__REGENESIS__.setShotById(id), sid);
      await page.waitForTimeout(300);
      const outPng = path.join(outdir, `threejs_${sid}.png`);
      await page.screenshot({ path: outPng, timeout: 30000 });
      shotResults.push({ id: sid, file: path.basename(outPng), stats });
      console.log(`[threejs] captured ${sid} | tris=${stats.triangles} calls=${stats.calls}`);
    }

    const lodResults = [];
    for (const rel of lodChecks) {
      const st = await page.evaluate((u) => window.__REGENESIS__.loadGLB(u), rel);
      lodResults.push(st);
      console.log(`[threejs] LOD loaded ${rel} | tris=${st.triangles} calls=${st.calls} geoms=${st.geometries} tex=${st.textures}`);
    }

    const report = {
      passed: consoleErrors.length === 0 && pageErrors.length === 0,
      model: modelRel,
      console_errors: consoleErrors,
      page_errors: pageErrors,
      shots: shotResults,
      lod_checks: lodResults,
    };
    const rpath = path.join(outdir, 'threejs_verify_report.json');
    fs.writeFileSync(rpath, JSON.stringify(report, null, 2));
    console.log(`[threejs] report -> ${rpath} (passed=${report.passed})`);
    if (!report.passed) {
      console.error('Errors:', { consoleErrors, pageErrors });
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
