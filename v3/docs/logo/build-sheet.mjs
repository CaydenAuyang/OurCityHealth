// Builds the logo comparison sheet: the three directions in marks.mjs, each shown where it will
// live, at real size: the masthead on the night front door, a phone's masthead, the browser tab at
// 16 and 32 px, large on night, and the masthead on a day page. Also writes each mark as SVG files.
//
//   node v3/docs/logo/build-sheet.mjs <backgrounds folder> <out.html>
//
// The backgrounds folder holds three screenshots of the built site with its masthead hidden:
// night-wide.jpg (the front door's top, 1240 px wide at 2x), night-phone.jpg (390 px wide at 2x)
// and day-wide.jpg (New York's page top, 1240 px wide at 2x). The fonts are the site's own cuts.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DAY, DIRECTIONS, NIGHT, NOW, svg, tile } from './marks.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const fonts = join(here, '../../site/src/fonts');
const [bgDir, outFile] = process.argv.slice(2);
if (!bgDir || !outFile) throw new Error('usage: node build-sheet.mjs <backgrounds folder> <out.html>');

const b64 = (p, type) => `data:${type};base64,${readFileSync(p).toString('base64')}`;
const serif = b64(join(fonts, 'noto-serif-display-latin.woff2'), 'font/woff2');
const sans = b64(join(fonts, 'archivo-latin.woff2'), 'font/woff2');
const bg = Object.fromEntries(['night-wide', 'night-phone', 'day-wide'].map((n) => [n, b64(join(bgDir, `${n}.jpg`), 'image/jpeg')]));

// The SVG files, for whoever builds the chosen one into the site.
const svgDir = join(here, 'svg');
mkdirSync(svgDir, { recursive: true });
for (const d of DIRECTIONS) {
  writeFileSync(join(svgDir, `${d.letter.toLowerCase()}-${d.id}-night.svg`), svg(d, NIGHT, { size: 48 }) + '\n');
  writeFileSync(join(svgDir, `${d.letter.toLowerCase()}-${d.id}-day.svg`), svg(d, DAY, { size: 48 }) + '\n');
  writeFileSync(join(svgDir, `${d.letter.toLowerCase()}-${d.id}-favicon.svg`), tile(d, { size: 32 }) + '\n');
}

// The wordmarks: the headline serif or a spaced sans, run together or as three words.
const WORDS = [
  { id: 'serif-one', type: 'serif', text: 'OurCityHealth', name: 'Headline serif, run together' },
  { id: 'serif-three', type: 'serif', text: 'Our City Health', name: 'Headline serif, three words' },
  { id: 'sans-one', type: 'sans', text: 'OurCityHealth', name: 'Spaced sans, run together' },
  { id: 'sans-three', type: 'sans', text: 'Our City Health', name: 'Spaced sans, three words' },
];
// Each direction is shown with the wordmark that suits it best; the grid further down has every pairing.
const PAIR = { ring: 'serif-three', threads: 'sans-three', meet: 'serif-one' };
const word = (id) => WORDS.find((w) => w.id === id);
const wm = (w, size = 'nav') => `<span class="wm wm--${w.type} wm--${size}">${w.text}</span>`;
const LINKS = '<nav class="links"><span>Cities</span><span>Rankings</span><span>Find</span><span>How to read it</span></nav>';

const mast = (d, w, theme) => `
  <div class="strip strip--${theme}" style="background-image:url(${theme === 'day' ? bg['day-wide'] : bg['night-wide']})">
    <div class="mast mast--${theme}"><span class="home">${svg(d, theme === 'day' ? DAY : NIGHT, { size: 34 })}${wm(w)}</span>${LINKS}</div>
  </div>`;
const phone = (d, w) => `
  <div class="phone" style="background-image:url(${bg['night-phone']})">
    <div class="mast mast--night mast--phone"><span class="home">${svg(d, NIGHT, { size: 32 })}${wm(w, 'phone')}</span><span class="menu">Menu</span></div>
  </div>`;
const tabs = (d, w) => `
  <div class="tabs">
    <div class="tabbar tabbar--light"><span class="tab">${tile(d, { size: 16 })}<span>New York · ${w.text}</span></span><span class="tab tab--off">${tile(d, { size: 16 })}<span>London · ${w.text}</span></span></div>
    <div class="tabbar tabbar--dark"><span class="tab">${tile(d, { size: 16 })}<span>New York · ${w.text}</span></span><span class="tab tab--off">${tile(d, { size: 16 })}<span>London · ${w.text}</span></span></div>
    <div class="icons">
      <figure>${tile(d, { size: 32 })}<figcaption>32 px</figcaption></figure>
      <figure>${tile(d, { size: 16 })}<figcaption>16 px</figcaption></figure>
      <figure><canvas class="zoom" width="16" height="16" data-icon="${d.id}"></canvas><figcaption>16 px, pixels shown 4×</figcaption></figure>
      <figure class="on-light">${tile(d, { size: 32 })}${tile(d, { size: 16 })}<figcaption>On a light tab strip</figcaption></figure>
    </div>
  </div>`;
const large = (d, w) => `
  <div class="large">${svg(d, NIGHT, { size: 168 })}${wm(w, 'large')}</div>`;

const section = (d) => {
  const w = word(PAIR[d.id]);
  return `
  <section class="dir" id="${d.letter.toLowerCase()}">
    <header class="dir__head">
      <div class="dir__badge">${svg(d, NIGHT, { size: 64 })}</div>
      <div>
        <h2><span class="dir__letter">${d.letter}.</span> ${d.name}</h2>
        <p>${d.idea}</p>
        <p class="note">Shown with the ${w.name.toLowerCase()}. Every other pairing is in the grid below.</p>
      </div>
    </header>
    <h3>Masthead on the front door, at real size</h3>
    <div class="scroll">${mast(d, w, 'night')}</div>
    <div class="pair">
      <div><h3>Phone masthead, 390 px</h3><div class="scroll">${phone(d, w)}</div></div>
      <div><h3>Browser tab</h3>${tabs(d, w)}</div>
    </div>
    <h3>Large on night</h3>
    ${large(d, w)}
    <h3>Masthead on a day page (New York)</h3>
    <div class="scroll">${mast(d, w, 'day')}</div>
  </section>`;
};

const grid = `
  <div class="scroll"><table class="grid">
    <thead><tr><th></th>${DIRECTIONS.map((d) => `<th>${d.letter}. ${d.name}</th>`).join('')}</tr></thead>
    <tbody>${WORDS.map((w) => `<tr><th>${w.name}</th>${DIRECTIONS.map((d) => `<td><span class="home">${svg(d, NIGHT, { size: 34 })}${wm(w)}</span></td>`).join('')}</tr>`).join('')}
      <tr class="day"><th>On a day page</th>${DIRECTIONS.map((d) => `<td><span class="home">${svg(d, DAY, { size: 34 })}${wm(word(PAIR[d.id]))}</span></td>`).join('')}</tr>
    </tbody>
  </table></div>`;

// The 16 px icon drawn into a 16 by 16 canvas and blown up, so its real pixels can be judged.
const icons = Object.fromEntries(DIRECTIONS.map((d) => [d.id, tile(d, { size: 16 })]));

const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Logo directions</title>
<meta name="claude:search" content="A comparison sheet of three logo directions for a civic city dashboard, each shown at real size in a night masthead, a phone header, browser tabs at 16 and 32 pixels, large on a dark ground and on a light page. A grid pairs each mark with four wordmarks. It looks like a brand identity proof sheet.">
<style>
/* VOICE a designer's proof sheet: calm, exact, every mark at the size it will be seen
   IDEA the printer's brand proof: one direction to a sheet, each in its real settings
   PICTURE the masthead itself on the night globe, then tabs, phone, large lockup and day page
   COLOUR the site's own night #05070d, white, sodium #ffb23f, search blue #5b9bf0; day paper #f3f6fa and ink
   TYPE Noto Serif Display (the site's headline serif) + Archivo (the site's sans)
   LAYOUT one column to 1240 px; masthead strips full width; phone and tabs side by side, stacked under 900 px */
@font-face{font-family:"OCH Serif";src:url(${serif}) format("woff2-variations");font-weight:100 900;font-stretch:62.5% 100%}
@font-face{font-family:"OCH Sans";src:url(${sans}) format("woff2-variations");font-weight:100 900;font-stretch:62% 125%}
:root{color-scheme:dark;--night:#05070d;--night2:#0b1026;--ink:#fff;--ink2:#b3bccf;--ink3:#8690a7;--rule:rgb(255 255 255 / .14);--day:#f3f6fa;--dayink:#0c1524;--sodium:#ffb23f}
*{box-sizing:border-box;min-width:0}
html,body{background:var(--night);color:var(--ink)}
body{margin:0;font:17px/1.55 "OCH Sans",system-ui,sans-serif;font-stretch:100%;-webkit-font-smoothing:antialiased;overflow-x:clip}
.page{max-width:1272px;margin:0 auto;padding:clamp(28px,4vw,56px) max(16px,env(safe-area-inset-left))}
h1{font:340 clamp(44px,7vw,84px)/0.92 "OCH Serif",serif;font-stretch:62.5%;letter-spacing:-.02em;margin:0 0 18px}
.lead{max-width:44rem;color:var(--ink2);margin:0}
.lead b{color:var(--ink);font-weight:550}
.jump{display:flex;flex-wrap:wrap;gap:10px 22px;margin:22px 0 0;padding:0;list-style:none}
.jump a{color:var(--ink);text-decoration:underline;text-underline-offset:.25em;text-decoration-thickness:1px}
.now{display:flex;align-items:center;gap:16px;margin-top:28px;color:var(--ink3);font-size:15px}
.now .home{color:var(--ink)}
.dir{border-top:1px solid var(--rule);margin-top:56px;padding-top:40px}
.dir__head{display:grid;grid-template-columns:64px minmax(0,1fr);gap:24px;align-items:start;margin-bottom:28px}
.dir__badge svg{display:block}
h2{font:360 clamp(34px,4.4vw,52px)/1.02 "OCH Serif",serif;font-stretch:66%;letter-spacing:-.015em;margin:0 0 8px}
.dir__letter{color:var(--sodium)}
.dir__head p{margin:0;max-width:46rem;color:var(--ink2)}
.dir__head .note{margin-top:6px;font-size:15px;color:var(--ink3)}
h3{font:500 13px/1.3 "OCH Sans",sans-serif;font-stretch:112%;letter-spacing:.005em;color:var(--ink3);margin:30px 0 10px}
.scroll{overflow-x:auto}
.strip{position:relative;width:100%;min-width:760px;height:150px;background-size:1240px auto;background-position:0 0;background-repeat:no-repeat;background-color:var(--night);border-radius:2px}
.strip--day{height:330px;background-color:var(--day)}
.mast{position:absolute;inset:0 0 auto 0;height:68px;padding:0 38px;display:flex;align-items:center;justify-content:space-between;gap:24px;font:500 15px/1 "OCH Sans",sans-serif;font-stretch:108%}
.mast--night{color:#fff}
.mast--day{color:var(--dayink)}
.home{display:inline-flex;align-items:center;gap:11px;white-space:nowrap}
.home svg{flex:none;display:block}
.links{display:flex;gap:32px;white-space:nowrap}
.wm{white-space:nowrap;line-height:1}
.wm--serif{font-family:"OCH Serif",serif;font-weight:430;font-stretch:72%;font-size:25px;letter-spacing:-.003em}
.wm--sans{font-family:"OCH Sans",sans-serif;font-weight:560;font-stretch:118%;font-size:15px;letter-spacing:.045em;word-spacing:.08em}
.wm--serif.wm--phone{font-size:23px}
.wm--sans.wm--phone{font-size:14px}
.wm--serif.wm--large{font-weight:340;font-stretch:62.5%;font-size:clamp(44px,9vw,92px);letter-spacing:-.02em}
.wm--sans.wm--large{font-weight:520;font-stretch:118%;font-size:clamp(22px,4.4vw,46px);letter-spacing:.035em}
.pair{display:grid;grid-template-columns:390px minmax(0,1fr);gap:40px;align-items:start}
.phone{position:relative;width:390px;height:100px;background-size:390px auto;background-repeat:no-repeat;background-color:var(--night);border-radius:2px}
.mast--phone{padding:0 16px;height:64px}
.menu{font-size:16px}
.tabs{display:grid;gap:10px}
.tabbar{display:flex;gap:2px;overflow:hidden;padding:6px 8px 0;height:40px;border-radius:2px;font:400 12px/1 system-ui,-apple-system,"Segoe UI",sans-serif}
.tabbar--light{background:#dee1e6;color:#1f1f1f}
.tabbar--dark{background:#1f1f1f;color:#e3e3e3}
.tab{display:flex;align-items:center;gap:8px;padding:0 14px;flex:0 1 220px;border-radius:8px 8px 0 0;white-space:nowrap;overflow:hidden}
.tab svg{flex:none}
.tabbar--light .tab{background:#fff}
.tabbar--dark .tab{background:#3c3c3c}
.tabbar .tab--off{background:none}
.icons{display:flex;flex-wrap:wrap;gap:22px;align-items:flex-end;margin-top:8px}
.icons figure{margin:0;display:flex;flex-direction:column;align-items:flex-start;gap:8px}
.icons figcaption{font-size:13px;color:var(--ink3)}
.icons .on-light{flex-direction:row;flex-wrap:wrap;align-items:center;gap:10px;background:#fff;padding:10px 12px;border-radius:2px}
.icons .on-light figcaption{color:#5f6368;flex-basis:100%}
.zoom{width:64px;height:64px;image-rendering:pixelated;display:block}
.large{display:flex;flex-wrap:wrap;align-items:center;gap:20px 36px;padding:44px clamp(20px,4vw,56px);background:radial-gradient(120% 140% at 15% 0%,#0b1026 0,var(--night) 70%);border-radius:2px}
.large svg{flex:none;max-width:40vw;height:auto}
.grid{border-collapse:collapse;width:100%;min-width:900px}
.grid th,.grid td{padding:18px 16px;text-align:left;border-bottom:1px solid var(--rule);vertical-align:middle}
.grid thead th{font:500 13px/1.3 "OCH Sans",sans-serif;font-stretch:112%;color:var(--ink3)}
.grid tbody th{font:500 13px/1.3 "OCH Sans",sans-serif;font-stretch:112%;color:var(--ink2);width:13rem}
.grid .day td,.grid .day th{background:var(--day);color:var(--dayink)}
.pick{margin-top:56px;border-top:1px solid var(--rule);padding-top:36px}
.pick p{margin:0 0 12px;max-width:46rem;color:var(--ink2)}
.pick p b{color:var(--ink);font-weight:550}
@media (max-width:900px){.pair{grid-template-columns:minmax(0,1fr)}}
@media (max-width:600px){.dir__head{grid-template-columns:minmax(0,1fr)}.dir__badge{display:none}}
</style>
</head>
<body>
<main class="page">
  <h1>Logo directions</h1>
  <p class="lead">Three marks for OurCityHealth, none of them stacked lines, each set where it will live: the masthead on the front door, a phone, the browser tab, large, and on a day page. Everything is at real size. <b>Nothing goes into the site until you pick.</b></p>
  <ul class="jump">${DIRECTIONS.map((d) => `<li><a href="#${d.letter.toLowerCase()}">${d.letter}. ${d.name}</a></li>`).join('')}<li><a href="#wordmarks">Wordmarks</a></li><li><a href="#pick">My pick</a></li></ul>
  <p class="now">Now: <span class="home">${svg(NOW, NIGHT, { size: 24 })}<span class="wm" style="font:600 15px/1 'OCH Sans';font-stretch:108%">OurCityHealth</span></span></p>
  ${DIRECTIONS.map(section).join('')}
  <section class="dir" id="wordmarks">
    <h2>Wordmarks</h2>
    <p class="lead">The headline serif (Noto Serif Display, set a little wider and heavier than the headline so it holds at 25 px) or the site's sans (Archivo, wide, with deliberate spacing), each as one word and as three. Every mark with every wordmark, in the night masthead; the last row is each direction's pairing on a day page.</p>
    ${grid}
  </section>
  <section class="pick" id="pick">
    <h2>My pick</h2>
    <p><b>A, the ring, with the headline serif as three words: Our City Health.</b> It holds up best at 16 px, where it is still a ring with a light in it; B shrinks to a streak in one corner and C to a small cross. It is also the thing a visitor clicks on the globe, so the mark and the page explain each other. Three words in the serif read as a name, not a product, which suits a free public page.</p>
    <p>One risk with A: a broken ring can read as a loading spinner. Nothing on the site turns it, and the light in the middle helps, but it is worth a look at the tab size above. B is the most alive and the closest to the front door; C says the most about the method.</p>
    <p>To choose, reply with a letter and a wordmark, for example "A, serif, three words". Mixing is fine.</p>
  </section>
</main>
<script>
{
  const icons = ${JSON.stringify(icons)};
  for (const c of document.querySelectorAll('canvas[data-icon]')) {
    const svgText = icons[c.dataset.icon];
    const img = new Image();
    img.onload = () => { const x = c.getContext('2d'); x.clearRect(0, 0, 16, 16); x.drawImage(img, 0, 0, 16, 16); };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgText);
  }
}
</script>
</body>
</html>
`;
writeFileSync(outFile, html);
console.log(`wrote ${outFile} (${(html.length / 1024).toFixed(0)} KB) and ${DIRECTIONS.length * 3} SVG files in ${svgDir}`);
