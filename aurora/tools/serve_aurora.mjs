#!/usr/bin/env node
/**
 * Hainan Online · Project Aurora — Standalone Local Preview Server.
 *
 * Serves ONLY `aurora/` (app/, engine/, assets/, node_modules/three/) on 127.0.0.1.
 * Strictly isolated from legacy runtime directories.
 *
 * Usage: node aurora/tools/serve_aurora.mjs [port]
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AURORA_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
};

export function resolveAuroraPath(urlPath) {
  let clean;
  try {
    clean = decodeURIComponent(new URL(urlPath, 'http://127.0.0.1').pathname);
  } catch {
    return null;
  }
  if (clean === '/' || clean === '/index.html') clean = '/app/index.html';
  else if (!clean.startsWith('/app/') && !clean.startsWith('/engine/') && !clean.startsWith('/assets/') && !clean.startsWith('/node_modules/') && !clean.startsWith('/spec/')) {
    clean = '/app' + clean;
  }
  const full = path.resolve(AURORA_ROOT, '.' + clean);
  if (!full.startsWith(AURORA_ROOT + path.sep)) return null;
  try {
    return fs.statSync(full).isFile() ? full : null;
  } catch {
    return null;
  }
}

export function startServer(port = 4173) {
  const server = http.createServer((req, res) => {
    const file = ['GET', 'HEAD'].includes(req.method) ? resolveAuroraPath(req.url) : null;
    if (!file) {
      res.writeHead(404, { 'Content-Type': 'text/plain' }).end('Not Found');
      return;
    }
    res.writeHead(200, {
      'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    });
    if (req.method === 'HEAD') res.end();
    else fs.createReadStream(file).pipe(res);
  });
  return new Promise((resolve) => {
    server.listen(port, '127.0.0.1', () => resolve(server));
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.argv[2] || process.env.AURORA_PORT || 4173);
  const srv = await startServer(port);
  const addr = srv.address();
  console.log(`Project Aurora Preview -> http://127.0.0.1:${addr.port}/`);
}
