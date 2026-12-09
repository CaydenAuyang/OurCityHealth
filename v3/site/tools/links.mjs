// The link check: every link, script, style, image and font a built page asks for on this site
// must exist in dist/, and every #fragment must name an element on the page it points to.
// With --share, each page's share picture (og:image) must exist too, so run `npm run share`
// first. Links to other sites are listed, not fetched: they are checked by a person or the audit.
// Run with `npm run links` after `npm run build`. Exits 1 on any broken link.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const dist = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist');
const share = process.argv.includes('--share');
// With OCH_BASE (e.g. /OurCityHealth/), every link on this site must start with it, as on GitHub
// Pages; the rest of the path is looked up in dist/. A root link that skips the base is broken.
const base = (process.env.OCH_BASE || '/').replace(/\/?$/, '/');
const pages = [];
const walk = (dir) => {
  for (const f of readdirSync(dir)) {
    const p = join(dir, f);
    if (statSync(p).isDirectory()) walk(p);
    else if (f.endsWith('.html')) pages.push(p);
  }
};
walk(dist);

const ids = new Map();
const idsOf = (file) => {
  if (!ids.has(file)) {
    const html = readFileSync(file, 'utf8');
    ids.set(file, new Set([...html.matchAll(/\s(?:id|name)="([^"]+)"/g)].map((m) => m[1])));
  }
  return ids.get(file);
};
const unescape = (s) => s.replace(/&amp;/g, '&').replace(/&#38;/g, '&').replace(/&quot;/g, '"');
/** The file a site path is served from, or undefined. */
const fileFor = (path) => {
  let p = decodeURIComponent(path.split('?')[0]);
  if (!(p + '/').startsWith(base)) return undefined;
  p = '/' + p.slice(base.length);
  const full = join(dist, p);
  if (!full.startsWith(dist)) return undefined;
  if (existsSync(full) && statSync(full).isFile()) return full;
  const index = join(full, 'index.html');
  return existsSync(index) ? index : undefined;
};

const problems = [];
const external = new Set();
let checked = 0;
let site;
for (const page of pages) {
  const html = readFileSync(page, 'utf8');
  const here = base + relative(dist, dirname(page)).split('\\').join('/') + '/';
  const self = here.replace(/\/+/g, '/');
  site ??= html.match(/<link rel="canonical" href="([^"]+)"/)?.[1]?.replace(new RegExp(`${self.slice(1)}$`), '');
  const refs = [...html.matchAll(/\s(href|src|srcset)="([^"]*)"/g)].map((m) => ({ attr: m[1], url: unescape(m[2]) }));
  if (share) {
    const og = html.match(/<meta property="og:image" content="([^"]+)"/)?.[1];
    if (og && site && og.startsWith(site)) refs.push({ attr: 'og:image', url: '/' + og.slice(site.length) });
  }
  for (const { attr, url } of refs) {
    if (attr === 'href' && html.includes(`rel="canonical" href="${url}"`)) continue;
    if (!url || /^(mailto|tel|javascript|data):/.test(url)) continue;
    if (/^https?:\/\//.test(url)) {
      external.add(url.split('#')[0]);
      continue;
    }
    checked++;
    const [path, frag] = url.split('#');
    const abs = path === '' ? self : path.startsWith('/') ? path : new URL(path, `http://x${self}`).pathname;
    const file = path === '' ? page : fileFor(abs);
    const where = `${relative(dist, page)}: ${attr}="${url}"`;
    if (!file) {
      problems.push(`${where} goes nowhere`);
      continue;
    }
    if (frag && file.endsWith('.html') && !idsOf(file).has(decodeURIComponent(frag))) problems.push(`${where}: no element with id "${frag}" there`);
  }
}

console.log(`links${base === '/' ? '' : ` under ${base}`}: ${pages.length} pages, ${checked} links on this site checked, ${external.size} addresses on other sites listed, ${problems.length} broken`);
if (process.argv.includes('--external')) for (const u of [...external].sort()) console.log(`  external: ${u}`);
for (const p of problems.slice(0, 200)) console.log(`  ${p}`);
if (problems.length > 200) console.log(`  ... and ${problems.length - 200} more`);
process.exit(problems.length ? 1 : 0);
