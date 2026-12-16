const express = require('express');
const path = require('path');
const {
  HTML_CACHE_CONTROL,
  IMMUTABLE_CACHE_CONTROL,
  createStaticAssetMiddleware,
} = require('./staticAssetPolicy.cjs');
const app = express();
const port = process.env.PORT || 3000;
const distDir = path.join(__dirname, 'dist');

app.disable('x-powered-by');
app.use(createStaticAssetMiddleware({ distDir }));

// Serve remaining static files from dist directory with explicit cache policy
app.use(express.static(distDir, {
  index: false,
  setHeaders: (res, filePath) => {
    const rel = path.relative(distDir, filePath).replace(/\\/g, '/');
    res.setHeader('Cache-Control', rel.startsWith('assets/') ? IMMUTABLE_CACHE_CONTROL : 'no-cache');
  },
}));

// Handle React Router - send all requests to index.html
app.get('*', (req, res) => {
  res.setHeader('Cache-Control', HTML_CACHE_CONTROL);
  res.sendFile(path.join(distDir, 'index.html'));
});

app.listen(port, '0.0.0.0', () => {
  console.log(`Changepreneurship platform running on port ${port}`);
});
