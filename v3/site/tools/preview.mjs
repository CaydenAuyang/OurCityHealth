// Builds a private preview from dist/ that works when served as plain files from any
// folder (for example as a multi-file artifact): every absolute URL becomes relative,
// directory links name their index.html, and each city's data files travel as one pack.
// The preview holds the three front doors, every city page, and the issue pages of the
// cities whose news or search is drawn. It is not the deployed site.
//
//   npm run build && node tools/preview.mjs        -> preview/
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, posix, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist');
const out = join(root, 'preview');
const dataDir = join(dist, 'data');
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

const cities = JSON.parse(readFileSync(join(dataDir, 'cities.json'), 'utf8')).cities;
const full = cities.filter((c) => existsSync(join(dataDir, 'news', `${c.id}.json`)) || existsSync(join(dataDir, 'search', `${c.id}.json`))).map((c) => c.id);

// Which pages go in.
const pages = ['a', 'b', 'c'];
for (const c of cities) {
  if (!existsSync(join(dist, c.id, 'index.html'))) continue;
  pages.push(c.id);
  if (full.includes(c.id)) for (const d of readdirSync(join(dist, c.id))) if (statSync(join(dist, c.id, d)).isDirectory()) pages.push(`${c.id}/${d}`);
}
const has = new Set(pages.map((p) => `/${p}/`));

const rel = (from, to) => {
  const r = posix.relative(posix.dirname(from), to);
  return r.startsWith('.') ? r : `./${r}`;
};

function html(page) {
  const self = `/${page}/index.html`;
  let s = readFileSync(join(dist, page, 'index.html'), 'utf8');
  const prefix = rel(self, '/x').slice(0, -1); // "../" or "../../"
  s = s.replace(/<html([^>]*?)data-base="[^"]*"/, `<html$1data-base="${prefix}" data-index="index.html" data-pack`);
  s = s.replace(/\b(href|src)="(\/[^"]*)"/g, (m, attr, url) => {
    if (url.startsWith('//')) return m;
    const [path, hash = ''] = url.split('#');
    const tail = hash ? `#${hash}` : '';
    if (path === '/') return `${attr}="${rel(self, '/index.html')}${tail}" target="_top"`;
    if (path.endsWith('/')) {
      if (!has.has(path)) return `${attr}="#" data-preview-missing aria-disabled="true"`;
      return `${attr}="${rel(self, `${path}index.html`)}${tail}"`;
    }
    if (path.startsWith('/data/')) return `${attr}="#" data-preview-missing aria-disabled="true"`;
    return `${attr}="${rel(self, path)}${tail}"`;
  });
  s = s.replace(/srcset="(\/[^"]*)"/g, (m, url) => `srcset="${rel(self, url)}"`);
  mkdirSync(join(out, page), { recursive: true });
  writeFileSync(join(out, page, 'index.html'), s);
}
pages.forEach(html);

// Assets: styles and scripts, with their own absolute URLs made relative, and with the
// build's content hashes taken out of their names. With steady names a later change to a
// script or a style sheet republishes that one file, not every page that links to it.
const assets = readdirSync(join(dist, '_astro')).sort();
const hashed = /^(.*)\.([A-Za-z0-9_-]{8})\.(js|css|woff2)$/;
const pageHtml = pages.map((p) => [p, readFileSync(join(dist, p, 'index.html'), 'utf8')]);
const kind = (p) => (p.includes('/') ? 'issue' : p.length === 1 ? p : 'city');
const taken = new Set();
const names = new Map();
for (const f of assets) {
  const m = f.match(hashed);
  if (!m) {
    names.set(f, f);
    continue;
  }
  const stem = m[1].replace('.astro_astro_type_script_index_0_lang', '').replace(/^_+|_+$/g, '');
  let name = `${stem}.${m[3]}`;
  if (assets.filter((x) => x.match(hashed)?.[1] === m[1] && x.endsWith(m[3])).length > 1) {
    // Several files share a stem (each page's own script is "index"): name it for the first page that uses it.
    const user = pageHtml.find(([, h]) => h.includes(f));
    name = `${stem}-${user ? kind(user[0]) : 'x'}.${m[3]}`;
  }
  while (taken.has(name)) name = name.replace(/\.(\w+)$/, '_.$1');
  taken.add(name);
  names.set(f, name);
}
// The artifact host keeps names that start with "_" for itself, so the folder is "assets" here.
const rename = (text) => {
  for (const [from, to] of names) if (from !== to) text = text.split(from).join(to);
  return text.split('_astro/').join('assets/');
};
mkdirSync(join(out, 'assets'), { recursive: true });
for (const f of assets) {
  const src = join(dist, '_astro', f);
  const to = join(out, 'assets', names.get(f));
  if (f.endsWith('.css')) writeFileSync(to, rename(readFileSync(src, 'utf8').replace(/url\(\/_astro\//g, 'url(./')));
  else if (f.endsWith('.js')) writeFileSync(to, rename(readFileSync(src, 'utf8').replace(/function\((\w)\)\{return`\/`\+\1\}/g, 'function($1){return`../`+$1}')));
  else cpSync(src, to);
}
for (const p of pages) {
  const file = join(out, p, 'index.html');
  writeFileSync(file, rename(readFileSync(file, 'utf8')));
}
cpSync(join(dist, 'globe'), join(out, 'globe'), { recursive: true });

// Data: one pack per city with the files its score reads.
mkdirSync(join(out, 'data', 'pack'), { recursive: true });
for (const c of cities) {
  const pack = {};
  const dir = join(dataDir, 'official', c.id);
  if (existsSync(dir)) for (const f of readdirSync(dir)) pack[`official/${c.id}/${f}`] = JSON.parse(readFileSync(join(dir, f), 'utf8'));
  for (const kind of ['news', 'search']) {
    const f = join(dataDir, kind, `${c.id}.json`);
    if (existsSync(f)) pack[`${kind}/${c.id}.json`] = JSON.parse(readFileSync(f, 'utf8'));
  }
  // The playhead reads only the values. Everything else in a file stays on the site, not in the pack.
  for (const [k, v] of Object.entries(pack)) {
    if (v.components) pack[k] = { components: v.components.map((x) => ({ values: x.values.map(({ period, period_end, value }) => ({ period, period_end, value })) })) };
    else if (v.categories) pack[k] = { months: v.months, categories: Object.fromEntries(Object.entries(v.categories).map(([id, cat]) => [id, { share: cat.share }])) };
  }
  writeFileSync(join(out, 'data', 'pack', `${c.id}.json`), JSON.stringify(pack));
}

// The shell: a bar to move between the three doors, and the page itself in a frame.
const first = full[0] ?? cities[0]?.id;
writeFileSync(
  join(out, 'index.html'),
  `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OurCityHealth: three front doors</title>
<meta name="claude:search" content="A private preview of three front door designs for a city data site, with a redesigned city page. A bar at the top switches between the three directions and a city page, and can narrow the page to phone or tablet width. Dark interface with a framed page below.">
<style>
  html, body { height: 100%; margin: 0; background: #05070d; color: #e9edf5; font: 500 13px/1.2 system-ui, sans-serif; }
  body { display: grid; grid-template-rows: auto 1fr; }
  nav { display: flex; align-items: center; gap: 4px; padding: 6px 10px; border-bottom: 1px solid rgb(255 255 255 / .14); overflow-x: auto; white-space: nowrap; }
  nav b { font-weight: 600; margin-right: 10px; color: #8690a7; }
  button { font: inherit; color: #b3bccf; background: none; border: 0; padding: 7px 10px; border-radius: 99px; cursor: pointer; }
  button:hover { color: #fff; }
  button[aria-pressed="true"] { background: #fff; color: #05070d; }
  button:focus-visible { outline: 2px solid #ffb23f; outline-offset: 1px; }
  .gap { flex: 1; min-width: 12px; }
  main { min-height: 0; display: grid; justify-items: center; background: #000; }
  iframe { width: 100%; height: 100%; border: 0; background: #05070d; transition: width .4s cubic-bezier(.16,1,.3,1); }
</style>
</head>
<body>
<nav aria-label="Preview">
  <b>Front doors</b>
  <button type="button" data-go="a/index.html" aria-pressed="true">A · Earth at night</button>
  <button type="button" data-go="b/index.html" aria-pressed="false">B · One sentence</button>
  <button type="button" data-go="c/index.html" aria-pressed="false">C · The score</button>
  <button type="button" data-go="${first}/index.html" aria-pressed="false">City page</button>
  <span class="gap"></span>
  <button type="button" data-w="390px" aria-pressed="false">Phone</button>
  <button type="button" data-w="820px" aria-pressed="false">Tablet</button>
  <button type="button" data-w="100%" aria-pressed="true">Full</button>
</nav>
<main><iframe src="a/index.html" title="The page being previewed" allow="autoplay; fullscreen"></iframe></main>
<script>
  const frame = document.querySelector('iframe');
  const names = { 'door-a': 'a/index.html', 'door-b': 'b/index.html', 'door-c': 'c/index.html', 'city': '${first}/index.html' };
  const press = (sel, el) => document.querySelectorAll(sel).forEach((b) => b.setAttribute('aria-pressed', String(b === el)));
  document.querySelectorAll('[data-go]').forEach((b) => b.addEventListener('click', () => {
    frame.src = b.dataset.go;
    press('[data-go]', b);
    const name = Object.keys(names).find((k) => names[k] === b.dataset.go);
    if (name) try { history.replaceState(null, '', '#' + name); } catch (e) {}
  }));
  document.querySelectorAll('[data-w]').forEach((b) => b.addEventListener('click', () => { frame.style.width = b.dataset.w; press('[data-w]', b); }));
  const open = () => {
    const go = names[location.hash.slice(1)];
    const b = go && document.querySelector('[data-go="' + go + '"]');
    if (b) b.click();
  };
  addEventListener('hashchange', open);
  open();
</script>
</body>
</html>
`,
);

// What changed since the preview was last published: --changed lists it, --mark records it.
import { createHash } from 'node:crypto';
const list = {};
let bytes = 0;
const walk = (d) => {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    if (statSync(p).isDirectory()) walk(p);
    else {
      const buf = readFileSync(p);
      bytes += buf.length;
      list[relative(out, p).split('\\').join('/')] = createHash('sha256').update(buf).digest('hex').slice(0, 16);
    }
  }
};
walk(out);
const stamp = join(root, '.preview-published.json');
const before = existsSync(stamp) ? JSON.parse(readFileSync(stamp, 'utf8')) : {};
const changed = Object.keys(list).filter((f) => before[f] !== list[f]);
const removed = Object.keys(before).filter((f) => !(f in list));
if (process.argv.includes('--mark')) writeFileSync(stamp, JSON.stringify(list));
if (process.argv.includes('--changed')) writeFileSync(join(root, '.preview-changed.json'), JSON.stringify({ changed, removed }));
console.log(`preview: ${Object.keys(list).length} files, ${(bytes / 1048576).toFixed(1)} MB, ${pages.length} pages, in ${relative(process.cwd(), out)}; ${changed.length} changed and ${removed.length} removed since the last publish`);
