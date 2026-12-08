// Takes the front door's still pictures and writes down where they were drawn from.
//
// The still is what a visitor sees with no script or no WebGL: the opening view of the Earth,
// drawn once. It is a screenshot of the live globe with every lamp lit and nothing over it, at
// one wide and one tall window. Beside each picture this writes the view it was drawn from
// (src/config/still.json), so that without WebGL the page can still run its three lines to the
// city the picture was framed on (scripts/front.ts, stillOn).
//
// Run it again whenever the opening view, the lights or the night picture change:
//
//   npm run build && node tests/serve.mjs &      (the built site on :4321)
//   node tools/still.mjs
//
// It opens the page as a visitor with no region (time zone UTC), which is the view the still
// should show to everyone.
import { writeFile } from 'node:fs/promises';
import { chromium } from 'playwright';
import sharp from 'sharp';

const URL_ = process.env.SITE ?? 'http://localhost:4321/';
const SHOTS = [
  { name: 'wide', w: 1600, h: 1000, dpr: 1 },
  { name: 'tall', w: 390, h: 844, dpr: 2 },
];
const root = new URL('..', import.meta.url);
const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const out = {};
for (const s of SHOTS) {
  const ctx = await browser.newContext({ viewport: { width: s.w, height: s.h }, deviceScaleFactor: s.dpr, timezoneId: 'UTC' });
  const page = await ctx.newPage();
  await page.addInitScript(() => {
    window.ochStill = true;
  });
  await page.goto(URL_, { waitUntil: 'networkidle' });
  await page.waitForSelector('[data-earth].is-live', { timeout: 60000 });
  // At rest the page writes down the view it is showing.
  await page.waitForFunction(() => Boolean(document.querySelector('[data-earth]')?.dataset.view), null, { timeout: 60000 });
  await page.waitForTimeout(2500);
  const view = JSON.parse(await page.evaluate(() => document.querySelector('[data-earth]').dataset.view));
  await page.addStyleTag({ content: '.mast, .earth__words, .earth__ties, .earth__tag, .earth__note { visibility: hidden !important; }' });
  await page.waitForTimeout(400);
  const png = await page.screenshot({ clip: { x: 0, y: 0, width: s.w, height: s.h } });
  const file = new URL(`public/globe/still-${s.name}.webp`, root);
  const info = await sharp(png).webp({ quality: 80, effort: 6 }).toFile(file.pathname);
  const round = (n, d) => Number(n.toFixed(d));
  out[s.name] = { w: view.w, h: view.h, cx: round(view.cx, 1), cy: round(view.cy, 1), r: round(view.r, 1), lat: round(view.lat, 3), lon: round(view.lon, 3), city: view.city };
  console.log(`still-${s.name}.webp ${info.width}x${info.height} ${info.size} bytes`, out[s.name]);
  await ctx.close();
}
await browser.close();
await writeFile(new URL('src/config/still.json', root), JSON.stringify(out, null, 2) + '\n');
