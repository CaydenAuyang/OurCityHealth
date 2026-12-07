// Frame-rate trace for the front door: idle spin, a drag, the flick's momentum,
// and the dive into London, on an iPhone 11 sized viewport. Writes a summary
// (and, with a third argument, a Chrome performance trace that opens in the
// Performance panel of Chrome's developer tools). Run after `npm run build`:
//   node tests/frame-rate.mjs <label> <cpu-throttle> [trace.json] [summary.json]
// Headless Chromium has no GPU here: WebGL runs in software (SwiftShader), so
// these figures are a floor, not what a phone's GPU does.
import { writeFileSync } from 'node:fs';
import { chromium, devices } from '@playwright/test';
import { serve } from './serve-free-port.mjs';

const [, , label = 'run', throttle = '1', tracePath, outPath] = process.argv;
const { url: base, close } = await serve();
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const ctx = await b.newContext({ ...devices['iPhone 11'], reducedMotion: 'no-preference' });
const p = await ctx.newPage();
const cdp = await ctx.newCDPSession(p);
if (+throttle > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: +throttle });
await p.goto(`${base}/`, { waitUntil: 'load' });
await p.waitForFunction(() => document.querySelector('[data-globe]')?.dataset.live === 'webgl', null, { timeout: 15000 });
await p.evaluate(() => {
  window.__f = [];
  const loop = (t) => { window.__f.push(t); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
});
if (tracePath) await b.startTracing(p, { path: tracePath, screenshots: false, categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline.frame', 'gpu', 'viz'] });
const phases = [];
const mark = async (name) => phases.push([name, await p.evaluate(() => window.__f.length)]);
await mark('spin');
await p.waitForTimeout(4000);
await mark('drag');
const g = await p.locator('[data-globe]').boundingBox();
const cx = g.x + g.width / 2, cy = g.y + g.height / 2;
// A horizontal flick with a mouse-style pointer (touch drags tilt via pan-y only).
await p.mouse.move(cx - 120, cy);
await p.mouse.down();
for (let i = 0; i < 20; i++) { await p.mouse.move(cx - 120 + i * 14, cy + i * 2); await p.waitForTimeout(8); }
await p.mouse.up();
await mark('momentum');
await p.waitForTimeout(2500);
await mark('dive');
const nav = p.waitForURL('**/london/', { timeout: 8000 });
const t0 = Date.now();
await p.evaluate(() => document.querySelector('a[data-city="london"]').click());
// Read frame times before the page unloads.
let frames;
const read = async () => (frames = await p.evaluate(() => window.__f).catch(() => frames));
while (Date.now() - t0 < 1150) { await read(); await p.waitForTimeout(100); }
await nav;
const navMs = Date.now() - t0;
if (tracePath) await b.stopTracing();
const f = frames;
const stats = (a, z) => {
  const d = [];
  for (let i = Math.max(1, a); i < Math.min(z, f.length); i++) d.push(f[i] - f[i - 1]);
  d.sort((x, y) => x - y);
  const mean = d.reduce((s, x) => s + x, 0) / d.length;
  return { frames: d.length, fps: +(1000 / mean).toFixed(1), median_ms: +d[Math.floor(d.length / 2)].toFixed(2), p95_ms: +d[Math.floor(d.length * 0.95)].toFixed(2), over_20ms: d.filter((x) => x > 20).length };
};
const out = { label, measured: new Date().toISOString(), device: 'iPhone 11 viewport (414x896, DPR 2), Chromium headless, SwiftShader software WebGL', cpu_throttle: +throttle, phases: {} };
phases.push(['end', f.length]);
for (let i = 0; i < phases.length - 1; i++) out.phases[phases[i][0]] = stats(phases[i][1], phases[i + 1][1]);
out.dive_to_city_page_ms = navMs;
await b.close();
close();
console.log(JSON.stringify(out, null, 1));
if (outPath) writeFileSync(outPath, JSON.stringify(out, null, 1) + '\n');
