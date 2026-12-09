// A plain static server for dist/, used by the browser checks. It does nothing
// clever on purpose: the checks should see the files as a static host serves them.
// One exception: a file asked for with ?slowly is sent 2,000 bytes at a time with a
// pause after each, the way a slow line or a busy machine hands a page to a browser.
// An address with no file gets the site's own 404.html with the status 404, as GitHub Pages sends it.
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(fileURLToPath(new URL('../dist', import.meta.url)));
const port = Number(process.env.PORT ?? 4321);
// With OCH_BASE (e.g. /OurCityHealth/), serve dist/ only under that path, as GitHub Pages does.
const base = (process.env.OCH_BASE || '/').replace(/\/?$/, '/');
const types = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.md': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
};

createServer((req, res) => {
  const path = decodeURIComponent((req.url ?? '/').split('?')[0]);
  if (!(path + '/').startsWith(base)) {
    res.writeHead(404, { 'content-type': 'text/plain' });
    res.end('Not found (outside the base)');
    return;
  }
  let file = normalize(join(root, path.slice(base.length - 1)));
  if (file.startsWith(root) && existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!file.startsWith(root) || !existsSync(file)) {
    const missing = join(root, '404.html');
    const page = existsSync(missing) && !extname(file);
    res.writeHead(404, { 'content-type': page ? types['.html'] : 'text/plain' });
    res.end(page ? readFileSync(missing) : 'Not found');
    return;
  }
  res.writeHead(200, { 'content-type': types[extname(file)] ?? 'application/octet-stream' });
  if (/[?&]slowly\b/.test(req.url ?? '')) {
    const bytes = readFileSync(file);
    let sent = 0;
    const next = () => {
      if (res.destroyed) return;
      if (sent >= bytes.length) return void res.end();
      res.write(bytes.subarray(sent, (sent += 2000)));
      setTimeout(next, 8);
    };
    next();
    return;
  }
  createReadStream(file).pipe(res);
}).listen(port, '127.0.0.1', () => console.log(`dist served at http://127.0.0.1:${port}/`));
