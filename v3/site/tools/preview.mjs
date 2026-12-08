// Builds a private preview from dist/ that works when served as plain files from any
// folder (for example as a multi-file artifact): every absolute URL becomes relative,
// directory links name their index.html, and each city's data files travel as one pack.
// The preview holds the front door, every city page, the issue pages of the cities whose
// news or search is drawn, and a page of screen recordings. It is not the deployed site.
//
//   npm run build && node tools/preview.mjs        -> preview/
//   CLIPS=<folder> adds a recordings page from that folder's .mp4 files and its clips.json
//   ([{ "file", "title", "says", "phone" }]).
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
// The front door is the site's home page; here it lives in its own folder so that the
// preview's own index can be the bar around it.
const DOOR = 'door';
const pages = [DOOR];
for (const c of cities) {
  if (!existsSync(join(dist, c.id, 'index.html'))) continue;
  pages.push(c.id);
  if (full.includes(c.id)) for (const d of readdirSync(join(dist, c.id))) if (statSync(join(dist, c.id, d)).isDirectory()) pages.push(`${c.id}/${d}`);
}
const has = new Set(pages.map((p) => `/${p}/`));

const source = (page) => (page === DOOR ? join(dist, 'index.html') : join(dist, page, 'index.html'));
const rel = (from, to) => {
  const r = posix.relative(posix.dirname(from), to);
  return r.startsWith('.') ? r : `./${r}`;
};

function html(page) {
  const self = `/${page}/index.html`;
  let s = readFileSync(source(page), 'utf8');
  const prefix = rel(self, '/x').slice(0, -1); // "../" or "../../"
  s = s.replace(/<html([^>]*?)data-base="[^"]*"/, `<html$1data-base="${prefix}" data-index="index.html" data-pack`);
  s = s.replace(/\b(href|src)="(\/[^"]*)"/g, (m, attr, url) => {
    if (url.startsWith('//')) return m;
    const [path, hash = ''] = url.split('#');
    const tail = hash ? `#${hash}` : '';
    if (path === '/') return `${attr}="${rel(self, `/${DOOR}/index.html`)}${tail}"`;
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
const pageHtml = pages.map((p) => [p, readFileSync(source(p), 'utf8')]);
const kind = (p) => (p.includes('/') ? 'issue' : p === DOOR ? 'door' : 'city');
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

// Recordings: one clip per effect, playable on a phone.
const clipsDir = process.env.CLIPS;
const clips = clipsDir && existsSync(join(clipsDir, 'clips.json')) ? JSON.parse(readFileSync(join(clipsDir, 'clips.json'), 'utf8')).filter((c) => existsSync(join(clipsDir, c.file))) : [];
if (clips.length) {
  mkdirSync(join(out, 'recordings'), { recursive: true });
  for (const c of clips) cpSync(join(clipsDir, c.file), join(out, 'recordings', c.file));
  const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const fig = (c) => `<figure class="${c.phone ? 'phone' : ''}"><video src="${c.file}" controls playsinline muted loop preload="metadata"></video><figcaption><b>${esc(c.title)}</b> ${esc(c.says)}</figcaption></figure>`;
  writeFileSync(
    join(out, 'recordings', 'index.html'),
    `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Recordings</title>
<style>
  html { background: #05070d; color: #e9edf5; font: 400 15px/1.45 system-ui, sans-serif; }
  body { margin: 0; padding: 24px 16px 64px; max-width: 1180px; margin-inline: auto; }
  h1 { font-size: 22px; font-weight: 600; margin: 0 0 4px; }
  h2 { font-size: 13px; font-weight: 600; color: #8690a7; margin: 36px 0 12px; }
  p { color: #b3bccf; margin: 0; max-width: 60ch; }
  .grid { display: grid; gap: 28px 20px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 520px), 1fr)); }
  .grid.phones { grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr)); }
  figure { margin: 0; }
  video { display: block; width: 100%; height: auto; background: #000; border: 1px solid rgb(255 255 255 / .14); }
  figcaption { margin-top: 8px; color: #b3bccf; }
  figcaption b { color: #fff; font-weight: 600; }
</style>
</head>
<body>
<h1>Recordings</h1>
<p>One clip for each effect, taken from this build at full speed. Tap a clip to play it.</p>
<h2>On a desktop, 1440 by 900</h2>
<div class="grid">${clips.filter((c) => !c.phone).map(fig).join('')}</div>
<h2>On a phone, 390 by 844</h2>
<div class="grid phones">${clips.filter((c) => c.phone).map(fig).join('')}</div>
</body>
</html>
`,
  );
}

// The shell: a bar to move between the pages, and the page itself in a frame.
const first = full[0] ?? cities[0]?.id;
const firstIssue = pages.find((p) => p.startsWith(`${first}/`));
const stops = [
  ['door', `${DOOR}/index.html`, 'Front door'],
  ['city', `${first}/index.html`, 'City page'],
  firstIssue && ['issue', `${firstIssue}/index.html`, 'Issue page'],
  clips.length && ['recordings', 'recordings/index.html', 'Recordings'],
].filter(Boolean);
writeFileSync(
  join(out, 'index.html'),
  `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OurCityHealth: design preview</title>
<meta name="claude:search" content="A private preview of a city data site's design: an Earth at night front door, a city page drawn as a score, an issue page, and screen recordings of each effect. A bar at the top switches between them and can narrow the page to phone or tablet width.">
<style>
  html, body { height: 100%; margin: 0; background: #05070d; color: #e9edf5; font: 500 13px/1.2 system-ui, sans-serif; }
  body { display: grid; grid-template-rows: auto 1fr; }
  nav { display: flex; align-items: center; gap: 4px; padding: 6px 10px; border-bottom: 1px solid rgb(255 255 255 / .14); overflow-x: auto; white-space: nowrap; }
  button { font: inherit; color: #b3bccf; background: none; border: 0; padding: 7px 10px; border-radius: 99px; cursor: pointer; }
  button:hover { color: #fff; }
  button[aria-pressed="true"] { background: #fff; color: #05070d; }
  button:focus-visible { outline: 2px solid #ffb23f; outline-offset: 1px; }
  .gap { flex: 1; min-width: 12px; }
  main { min-height: 0; display: grid; justify-items: center; background: #000; }
  iframe { width: 100%; height: 100%; border: 0; background: #05070d; transition: width .4s cubic-bezier(.16,1,.3,1); }
  @media (max-width: 700px) { [data-w] { display: none; } }
</style>
</head>
<body>
<nav aria-label="Preview">
  ${stops.map(([, go, label], i) => `<button type="button" data-go="${go}" aria-pressed="${i === 0}">${label}</button>`).join('\n  ')}
  <span class="gap"></span>
  <button type="button" data-w="390px" aria-pressed="false">Phone</button>
  <button type="button" data-w="820px" aria-pressed="false">Tablet</button>
  <button type="button" data-w="100%" aria-pressed="true">Full</button>
</nav>
<main><iframe src="${DOOR}/index.html" title="The page being previewed" allow="autoplay; fullscreen"></iframe></main>
<script>
  const frame = document.querySelector('iframe');
  const names = ${JSON.stringify(Object.fromEntries(stops.map(([name, go]) => [name, go])))};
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
