// The accessibility checker (axe) over every built page, at a desktop width and a phone width.
// Lighthouse in CI runs the same rules on ten pages. Ten pages missed a fault that 57 issue pages
// had (a table that scrolls in a box the keyboard could not reach), because none of the ten opens
// on a long table. This tool reads every page instead (the audit's second run, 2026-12-10).
//
//   npm run build && npm run axe                 every page, both widths (about twenty minutes)
//   npm run axe -- /berlin/environment/ /find/   only the pages named
//   npm run axe -- --phone                       one width only (--desktop for the other)
//
// It reports failures of the rules tagged WCAG 2.0 to 2.2, levels A and AA, and axe's own best
// practices. What axe cannot decide by itself (text over a picture or a gradient) is counted and
// not failed: the audit measured those contrasts from the pixels. Exits 1 on any failure.
import { spawn } from 'node:child_process';
import { readdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright';

const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, '..', 'dist');
const axe = readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');
const args = process.argv.slice(2);
const named = args.filter((a) => !a.startsWith('--'));
const shapes = [
  ['desktop', devices['Desktop Chrome']],
  ['phone', devices['Pixel 7']],
].filter(([name]) => !args.some((a) => a === '--desktop' || a === '--phone') || args.includes(`--${name}`));

// Every page the build wrote. The folders at the top of dist/ that hold files and no pages are left out.
const pages = [];
const walk = (dir, path) => {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.isDirectory()) {
      if (path === '/' && ['_astro', 'data', 'globe', 'share'].includes(e.name)) continue;
      walk(join(dir, e.name), `${path}${e.name}/`);
    } else if (e.name === 'index.html') pages.push(path);
  }
};
if (named.length) pages.push(...named);
else walk(dist, '/');

// The site's own test server, on a port of its own so a run of the browser checks is not disturbed.
const port = Number(process.env.PORT ?? 4329);
const origin = `http://127.0.0.1:${port}`;
const server = spawn(process.execPath, [join(here, '..', 'tests', 'serve.mjs')], { env: { ...process.env, PORT: String(port), OCH_BASE: '/' }, stdio: 'ignore' });
const up = async () => {
  for (let i = 0; i < 50; i++) {
    try {
      await fetch(origin + '/');
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 100));
    }
  }
  throw new Error(`the test server did not start on port ${port}`);
};

let failed = 0;
try {
  await up();
  const browser = await chromium.launch();
  for (const [shape, device] of shapes) {
    const tally = new Map();
    let unsure = 0;
    let next = 0;
    const worker = async () => {
      // With motion reduced a page is simply there, so nothing is read while it is still arriving.
      const context = await browser.newContext({ ...device, reducedMotion: 'reduce' });
      const page = await context.newPage();
      while (next < pages.length) {
        const path = pages[next++];
        try {
          await page.goto(origin + path, { waitUntil: 'load' });
          await page.waitForTimeout(path === '/' ? 3500 : 500);
          await page.evaluate(axe);
          const found = await page.evaluate(async () => {
            const res = await window.axe.run(document, {
              runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
              resultTypes: ['violations', 'incomplete'],
            });
            return {
              violations: res.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, n: v.nodes.length, first: v.nodes[0]?.target.join(' ') ?? '' })),
              unsure: res.incomplete.length,
            };
          });
          unsure += found.unsure;
          for (const v of found.violations) {
            console.log(`${shape} ${path}  ${v.id} (${v.impact}, ${v.n}): ${v.help}  ${v.first}`);
            const t = tally.get(v.id) ?? { pages: 0, help: v.help };
            t.pages++;
            tally.set(v.id, t);
            failed++;
          }
        } catch (e) {
          console.log(`${shape} ${path}  could not be read: ${String(e.message).split('\n')[0]}`);
          failed++;
        }
      }
      await context.close();
    };
    await Promise.all(Array.from({ length: 3 }, worker));
    const rules = [...tally].map(([id, t]) => `${id} on ${t.pages}`).join(', ');
    console.log(`${shape}: ${pages.length} pages, ${tally.size ? `failing ${rules}` : 'no failures'}; ${unsure} checks axe could not decide`);
  }
  await browser.close();
} finally {
  server.kill();
}
process.exit(failed ? 1 : 0);
