// Screenshots of the front door for review: three widths, the liquid mid-wipe,
// the open layer, a dive frame, WebGL off and no script. Run after `npm run build`:
//   node tests/screens.mjs <out-dir>
import { mkdirSync } from 'node:fs';
import { chromium } from '@playwright/test';
import { serve } from './serve-free-port.mjs';

const out = process.argv[2] ?? 'screens';
mkdirSync(out, { recursive: true });
const GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const { url: base, close } = await serve();
const live = (p) => p.waitForFunction(() => document.querySelector('[data-globe]')?.dataset.live === 'webgl', null, { timeout: 15000 });
// Holds the idle spin still so the shots are comparable.
const settle = (p) => p.waitForTimeout(900);

const b = await chromium.launch({ args: GL });
for (const [w, h, name] of [
  [1440, 900, 'desktop-1440'],
  [820, 1180, 'tablet-820'],
  [390, 844, 'phone-390'],
]) {
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
  await p.goto(`${base}/`);
  await live(p);
  await settle(p);
  await p.screenshot({ path: `${out}/${name}.png` });
  if (name === 'desktop-1440') {
    // The liquid: sweep the pointer across the headline and catch it mid-wipe.
    const box = await p.$eval('[data-reveal-under]', (e) => {
      const r = e.getBoundingClientRect();
      return { x: r.left, y: r.top, w: r.width, h: r.height };
    });
    await p.mouse.move(box.x + 20, box.y + box.h * 0.4);
    for (let i = 0; i <= 24; i++) {
      await p.mouse.move(box.x + 20 + (box.w * 0.6 * i) / 24, box.y + box.h * (0.4 + 0.25 * Math.sin(i / 4)));
      await p.waitForTimeout(16);
    }
    await p.waitForTimeout(120);
    await p.screenshot({ path: `${out}/liquid-wipe-1440.png` });
    await p.mouse.move(5, h - 5);
    await p.waitForTimeout(2600);
    await p.click('[data-reveal-toggle]');
    await p.waitForTimeout(900);
    await p.screenshot({ path: `${out}/reveal-open-1440.png` });
    await p.click('[data-reveal-toggle]');
    // A frame from the dive.
    await p.focus('[data-globe]');
    await p.waitForTimeout(200);
    await p.keyboard.press('Enter');
    await p.waitForTimeout(650);
    await p.screenshot({ path: `${out}/dive-650ms-1440.png` });
  }
  await p.close();
}
await b.close();

// WebGL off: the still image.
const nogl = await chromium.launch({ args: ['--disable-gpu', '--disable-webgl', '--disable-3d-apis'] });
let p = await nogl.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
await p.goto(`${base}/`);
await p.waitForTimeout(1500);
await p.screenshot({ path: `${out}/webgl-off-1440.png` });
await nogl.close();

// No script, reduced motion.
const plain = await chromium.launch();
p = await (await plain.newContext({ javaScriptEnabled: false, viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
await p.goto(`${base}/`);
await p.screenshot({ path: `${out}/no-script-1440.png` });
p = await (await plain.newContext({ reducedMotion: 'reduce', viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
await p.goto(`${base}/`);
await p.waitForTimeout(1500);
await p.screenshot({ path: `${out}/reduced-motion-1440.png` });
await plain.close();
close();
console.log('screens written to', out);
