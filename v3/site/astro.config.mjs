// @ts-check
import { cpSync, createReadStream, existsSync, statSync } from 'node:fs';
import { join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'astro/config';

const dataDir = resolve(process.env.OCH_DATA_DIR ?? fileURLToPath(new URL('../data', import.meta.url)));

/**
 * Publishes the data files under /data/, unchanged. The pages are built from
 * these files, the playhead reads its values from them, and anyone can download
 * them. In dev they are served straight from v3/data.
 * @returns {import('astro').AstroIntegration}
 */
const publishData = () => ({
  name: 'och-publish-data',
  hooks: {
    'astro:build:done': ({ dir }) => {
      if (existsSync(dataDir)) cpSync(dataDir, join(fileURLToPath(dir), 'data'), { recursive: true });
    },
    'astro:server:setup': ({ server }) => {
      server.middlewares.use('/data', (req, res, next) => {
        const file = normalize(join(dataDir, decodeURIComponent((req.url ?? '').split('?')[0])));
        if (!file.startsWith(dataDir) || !existsSync(file) || !statSync(file).isFile()) return next();
        res.setHeader('content-type', file.endsWith('.json') ? 'application/json' : 'text/plain; charset=utf-8');
        createReadStream(file).pipe(res);
      });
    },
  },
});

// Static output only. City and question pages ship no WebGL and stay under
// the script budget in v3/docs/BRIEF.md section 6.
// `site` is where the pages will be served, for the sitemap and share links. Until launch picks a
// home, it is where the live demo is served today (v3/docs/DECISIONS.md, Thread 8).
export default defineConfig({
  output: 'static',
  site: process.env.OCH_SITE_URL ?? 'https://caydenauyang.github.io/OurCityHealth/',
  integrations: [publishData()],
});
