// Takes the share pictures after the build: serves dist/, opens /share/card/ once, and for each
// card in /share/cards.json draws it and saves dist/share/<name>.png at 1200 by 630.
// Run with `npm run share` after `npm run build`. Needs the Playwright browser.
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';

const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, '..', 'dist');
const port = Number(process.env.SHARE_PORT ?? 4399);
const server = spawn(process.execPath, [join(here, '..', 'tests', 'serve.mjs')], { env: { ...process.env, PORT: String(port) }, stdio: 'ignore' });
const origin = `http://127.0.0.1:${port}`;
try {
  for (let i = 0; ; i++) {
    try {
      if ((await fetch(`${origin}/share/cards.json`)).ok) break;
    } catch {}
    if (i > 50) throw new Error('the static server did not start');
    await new Promise((r) => setTimeout(r, 100));
  }
  const cards = await (await fetch(`${origin}/share/cards.json`)).json();
  mkdirSync(join(dist, 'share'), { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await page.goto(`${origin}/share/card/`, { waitUntil: 'networkidle' });
  const started = Date.now();
  for (const c of cards) {
    await page.evaluate((card) => window.drawCard(card), c);
    await page.locator('[data-card]').screenshot({ path: join(dist, 'share', `${c.name}.png`) });
  }
  await browser.close();
  console.log(`share: ${cards.length} pictures in ${((Date.now() - started) / 1000).toFixed(1)} s`);
} finally {
  server.kill();
}
