// Browser checks for the front door (DESIGN.md section 8): the keyboard path,
// reduced motion, WebGL off and no script. Run after `npm run build`:
//   npm run test:front
// Headless Chromium draws WebGL in software (SwiftShader), which is enough to
// check behaviour. Frame rate is measured separately (tests/frame-rate.mjs).
import { chromium } from '@playwright/test';
import { serve } from './serve-free-port.mjs';

const GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const results = [];
const ok = (name, pass, detail = '') => results.push(`${pass ? 'PASS' : 'FAIL'}  ${name}${detail ? '  (' + detail + ')' : ''}`);
const { url: base, close } = await serve();
// 1. Keyboard path with the live globe.
let b = await chromium.launch({ args: GL });
let p = await b.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
p.on('pageerror', (e) => errors.push(e.message));
await p.goto(`${base}/`);
await p.waitForFunction(() => document.querySelector('[data-globe]')?.dataset.live === 'webgl');
await p.focus('[data-globe]');
const posBefore = await p.$eval('a[data-city="london"]', (a) => a.style.left);
await p.keyboard.press('ArrowRight');
await p.waitForTimeout(700);
const posAfter = await p.$eval('a[data-city="london"]', (a) => a.style.left);
ok('Arrow key turns the globe', posBefore !== posAfter, `${posBefore} -> ${posAfter}`);
// Hong Kong starts round the back; focusing it turns the globe to it.
await p.focus('a[data-city="hong-kong"]');
await p.waitForTimeout(1500);
const hkFar = await p.$eval('a[data-city="hong-kong"]', (a) => a.classList.contains('is-far'));
ok('Focus on a city round the back turns it into view', !hkFar);
await Promise.all([p.waitForURL('**/hong-kong/'), p.keyboard.press('Enter')]);
ok('Enter on a city dives to its page', p.url().endsWith('/hong-kong/'));
const h1 = await p.$eval('h1', (h) => h.textContent);
ok('Dive lands on the city name', h1.trim() === 'Hong Kong', h1);
// Back button restores the globe.
await p.goBack();
await p.waitForTimeout(800);
const back = await p.evaluate(() => !document.querySelector('.dive-veil') && !document.documentElement.classList.contains('is-diving'));
ok('Back from the city shows the globe again', back);
// Skip: start a dive and press a key at once.
await p.goto(`${base}/`);
await p.waitForFunction(() => document.querySelector('[data-globe]')?.dataset.live === 'webgl');
const t0 = Date.now();
await p.evaluate(() => document.querySelector('a[data-city="new-york"]').click());
await p.waitForTimeout(100);
// Timed to when the city page's navigation commits, not to its load event, which
// depends on how fast the machine is.
await Promise.all([p.waitForURL('**/new-york/', { waitUntil: 'commit' }), p.keyboard.press('Escape')]);
ok('Any key skips the dive', Date.now() - t0 < 900, `${Date.now() - t0} ms until the city page started loading; the full dive is 1,200 ms`);
// Search.
await p.goto(`${base}/`);
await p.fill('#find-city', 'lond');
await Promise.all([p.waitForURL('**/london/'), p.keyboard.press('Enter')]);
ok('Search finds a city by the start of its name', p.url().endsWith('/london/'));
await p.goto(`${base}/`);
await p.fill('#find-city', '香港');
await Promise.all([p.waitForURL('**/hong-kong/'), p.keyboard.press('Enter')]);
ok('Search finds a city by its local name', p.url().endsWith('/hong-kong/'));
await p.goto(`${base}/`);
await p.fill('#find-city', 'Atlantis');
await p.keyboard.press('Enter');
await p.waitForTimeout(200);
ok('Search says when a city has no score', (await p.textContent('[data-find-status]')).includes('does not have a score'));
// Reveal toggle with the keyboard.
await p.focus('[data-reveal-toggle]');
await p.keyboard.press('Enter');
const open = await p.$eval('[data-reveal]', (r) => r.classList.contains('is-open') && getComputedStyle(r.querySelector('.reveal__under')).clipPath === 'none');
ok('Reveal button shows the measured layer', open);
await p.keyboard.press('Escape');
ok('Escape puts the headline back', !(await p.$eval('[data-reveal]', (r) => r.classList.contains('is-open'))));
ok('No script errors', errors.length === 0, errors.join('; '));
await b.close();

// 2. Reduced motion: no spin, no liquid, the dive is a cut.
b = await chromium.launch({ args: GL });
p = await b.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
await p.goto(`${base}/`);
await p.waitForFunction(() => document.querySelector('[data-globe]')?.dataset.live === 'webgl');
const a1 = await p.$eval('a[data-city="london"]', (a) => a.style.left);
await p.waitForTimeout(5000);
const a2 = await p.$eval('a[data-city="london"]', (a) => a.style.left);
ok('Reduced motion: the globe does not spin by itself', a1 === a2);
const toggleShown = await p.$eval('[data-reveal-toggle]', (t) => getComputedStyle(t).display !== 'none');
const under = await p.$eval('.reveal__under', (u) => getComputedStyle(u).clipPath);
ok('Reduced motion: static split, no wipe', !toggleShown && under === 'none');
const t1 = Date.now();
await Promise.all([p.waitForURL('**/london/', { waitUntil: 'commit' }), p.click('a[data-city="london"] .light__name')]);
ok('Reduced motion: the dive is a cut', Date.now() - t1 < 700, `${Date.now() - t1} ms until the city page started loading`);
await b.close();

// 3. WebGL off: still image, links work.
b = await chromium.launch({ args: ['--disable-webgl', '--disable-3d-apis'] });
p = await b.newPage({ viewport: { width: 1440, height: 900 } });
const e3 = [];
p.on('pageerror', (e) => e3.push(e.message));
await p.goto(`${base}/`);
await p.waitForTimeout(2500);
const live = await p.$eval('[data-globe]', (g) => g.dataset.live ?? 'still');
const stillVisible = await p.$eval('.globe__still', (s) => getComputedStyle(s).opacity !== '0' && s.getBoundingClientRect().width > 300);
ok('WebGL off: the still globe is shown', live === 'still' && stillVisible, `mode ${live}`);
await Promise.all([p.waitForURL('**/london/'), p.click('a[data-city="london"] .light__name')]);
ok('WebGL off: a light goes to its city', p.url().endsWith('/london/'));
await p.goto(`${base}/`);
await p.fill('#find-city', 'new york');
await Promise.all([p.waitForURL('**/new-york/'), p.keyboard.press('Enter')]);
ok('WebGL off: search works', p.url().endsWith('/new-york/'));
ok('WebGL off: no script errors', e3.length === 0, e3.join('; '));
await b.close();

// 4. No script at all.
b = await chromium.launch();
p = await b.newPage({ viewport: { width: 1440, height: 900 }, javaScriptEnabled: false });
await p.goto(`${base}/`);
const links = await p.$$eval('.front__cities a', (as) => as.map((a) => a.getAttribute('href')));
ok('No script: every city is a plain link', links.length > 0 && links.every((h) => /^\/[a-z-]+\/$/.test(h)), links.join(' '));
const reading = await p.$eval('.reveal__under', (u) => u.getBoundingClientRect().height > 100 && getComputedStyle(u).clipPath === 'none');
ok('No script: the measured layer reads in full under the headline', reading);
await b.close();
console.log(results.join('\n'));
close();
if (results.some((r) => r.startsWith('FAIL'))) process.exit(1);
