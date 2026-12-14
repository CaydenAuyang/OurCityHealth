// Writes the site's tab and home-screen icons from the ring (marks.mjs):
//   v3/site/public/favicon.svg          the favicon tile, drawn for 16 px
//   v3/site/public/favicon-32.png       the same tile at 32 px, for browsers without SVG icons
//   v3/site/public/apple-touch-icon.png 180 px, full bleed (the phone rounds the corners itself)
//
//   node v3/docs/logo/build-icons.mjs      (needs the site's Playwright: cd v3/site && npm ci)
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { tile, touch } from './marks.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const pub = join(here, '../../site/public');
const { chromium } = await import(join(here, '../../site/node_modules/playwright/index.mjs'));

// The SVG favicon has no size of its own, so the browser draws it at whatever the tab asks for.
const fav = tile({ size: 32 }).replace(/ width="32" height="32" aria-hidden="true"/, '');
writeFileSync(join(pub, 'favicon.svg'), fav + '\n');

const browser = await chromium.launch();
const shot = async (markup, size, out, transparent) => {
  const page = await browser.newPage({ viewport: { width: size, height: size }, deviceScaleFactor: 1 });
  await page.setContent(`<!doctype html><body style="margin:0;background:transparent">${markup}</body>`);
  await page.locator('svg').screenshot({ path: join(pub, out), omitBackground: transparent });
  await page.close();
};
await shot(tile({ size: 32 }), 32, 'favicon-32.png', true);
await shot(touch({ size: 180 }), 180, 'apple-touch-icon.png', false);
await browser.close();
console.log('wrote favicon.svg, favicon-32.png and apple-touch-icon.png in', pub);
