const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');

const IMMUTABLE_CACHE_CONTROL = 'public, max-age=31536000, immutable';
const HTML_CACHE_CONTROL = 'no-store';
const CONTENT_TYPES = Object.freeze({
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
});

function acceptsEncoding(header, encoding) {
  if (typeof header !== 'string' || header.length === 0) return false;
  const lower = header.toLowerCase();
  if (!lower.includes(encoding)) return false;
  return !new RegExp(`(?:^|,)\\s*${encoding}\\s*;\\s*q\\s*=\\s*0(?:\\.0+)?(?:\\s|,|$)`).test(lower);
}

function createStaticAssetMiddleware({
  distDir,
  maxCachedAssetBytes = 128 * 1024,
  maxCachedTotalBytes = 8 * 1024 * 1024,
} = {}) {
  const resolvedDist = path.resolve(distDir);
  const assetsDir = path.resolve(resolvedDist, 'assets');
  const assetsPrefix = `${assetsDir}${path.sep}`;
  const cache = new Map();
  let cachedTotalBytes = 0;
  let lastAssetsMtimeMs = -1;

  function syncAssetsMtime() {
    let stat;
    try {
      stat = fs.statSync(assetsDir);
    } catch {
      if (lastAssetsMtimeMs !== -1) {
        cache.clear();
        cachedTotalBytes = 0;
        lastAssetsMtimeMs = -1;
      }
      return false;
    }
    if (stat.mtimeMs !== lastAssetsMtimeMs) {
      cache.clear();
      cachedTotalBytes = 0;
      lastAssetsMtimeMs = stat.mtimeMs;
    }
    return true;
  }

  function resolveEntry(relative) {
    if (!syncAssetsMtime()) return null;
    if (cache.has(relative)) return cache.get(relative);

    const filePath = path.resolve(resolvedDist, relative);
    if (!filePath.startsWith(assetsPrefix)) return null;

    let stat;
    try {
      stat = fs.statSync(filePath);
    } catch {
      cache.set(relative, null);
      return null;
    }
    if (!stat.isFile()) {
      cache.set(relative, null);
      return null;
    }

    const ext = path.extname(filePath).toLowerCase();
    const contentType = CONTENT_TYPES[ext];
    if (!contentType || stat.size > maxCachedAssetBytes || cachedTotalBytes + stat.size > maxCachedTotalBytes) {
      cache.set(relative, null);
      return null;
    }

    const raw = fs.readFileSync(filePath);
    const br = zlib.brotliCompressSync(raw, {
      params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 6 },
    });
    const gzip = zlib.gzipSync(raw, { level: 6 });
    const entry = {
      contentType,
      raw,
      br: br.length < raw.length ? br : null,
      gzip: gzip.length < raw.length ? gzip : null,
    };
    cachedTotalBytes += raw.length;
    cache.set(relative, entry);
    return entry;
  }

  return function staticAssetMiddleware(req, res, next) {
    if (req.method !== 'GET' && req.method !== 'HEAD') return next();
    const relative = (req.path || '').replace(/^\/+/, '');
    if (!relative.startsWith('assets/')) return next();

    const entry = resolveEntry(relative);
    if (!entry) return next();

    const ae = req.headers?.['accept-encoding'];
    res.setHeader('Cache-Control', IMMUTABLE_CACHE_CONTROL);
    res.setHeader('Vary', 'Accept-Encoding');
    res.setHeader('Content-Type', entry.contentType);

    let payload = entry.raw;
    if (entry.br && acceptsEncoding(ae, 'br')) {
      res.setHeader('Content-Encoding', 'br');
      payload = entry.br;
    } else if (entry.gzip && acceptsEncoding(ae, 'gzip')) {
      res.setHeader('Content-Encoding', 'gzip');
      payload = entry.gzip;
    }

    res.setHeader('Content-Length', payload.length);
    if (req.method === 'HEAD') return res.status(200).end();
    return res.status(200).end(payload);
  };
}

module.exports = {
  IMMUTABLE_CACHE_CONTROL,
  HTML_CACHE_CONTROL,
  acceptsEncoding,
  createStaticAssetMiddleware,
};
