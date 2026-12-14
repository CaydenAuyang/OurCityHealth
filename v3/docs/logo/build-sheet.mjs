// Builds the wordmark sheet for the ring (direction A, picked 2026-12-10): the refined mark with
// each of the four wordmarks, at real size, where it will live: the masthead on the night front
// door, a phone's masthead across from "Menu", and the masthead on a day page. Also the favicon
// at 16 and 32 px, and the mark's SVG files.
//
//   node v3/docs/logo/build-sheet.mjs <backgrounds folder> <out.html>
//
// The backgrounds folder holds three screenshots of the built site with its masthead hidden:
// night-wide.jpg (the front door's top, 1240 px wide at 2x), night-phone.jpg (390 px wide at 2x)
// and day-wide.jpg (New York's page top, 1240 px wide at 2x). The fonts are the site's own cuts.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { CUTS, DAY, NIGHT, layout, stacked, svg, tile } from './marks.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const fonts = join(here, '../../site/src/fonts');
const [bgDir, outFile] = process.argv.slice(2);
if (!bgDir || !outFile) throw new Error('usage: node build-sheet.mjs <backgrounds folder> <out.html>');

const b64 = (p, type) => `data:${type};base64,${readFileSync(p).toString('base64')}`;
const serif = b64(join(fonts, 'noto-serif-display-latin.woff2'), 'font/woff2');
const sans = b64(join(fonts, 'archivo-latin.woff2'), 'font/woff2');
const bg = Object.fromEntries(['night-wide', 'night-phone', 'day-wide'].map((n) => [n, b64(join(bgDir, `${n}.jpg`), 'image/jpeg')]));

// The SVG files, for whoever builds the mark into the site.
const svgDir = join(here, 'svg');
mkdirSync(svgDir, { recursive: true });
writeFileSync(join(svgDir, 'a-ring-night.svg'), svg(NIGHT, { size: 48 }) + '\n');
writeFileSync(join(svgDir, 'a-ring-day.svg'), svg(DAY, { size: 48 }) + '\n');
writeFileSync(join(svgDir, 'a-ring-large-night.svg'), svg(NIGHT, { size: 168 }) + '\n');
writeFileSync(join(svgDir, 'a-ring-favicon.svg'), tile({ size: 32 }) + '\n');

// The four wordmarks: the headline serif or a spaced sans, run together or as three words.
const WORDS = [
  { n: 1, type: 'serif', text: 'OurCityHealth', name: 'Headline serif, one word' },
  { n: 2, type: 'serif', text: 'Our City Health', name: 'Headline serif, three words' },
  { n: 3, type: 'sans', text: 'OurCityHealth', name: 'Spaced sans, one word' },
  { n: 4, type: 'sans', text: 'Our City Health', name: 'Spaced sans, three words' },
];
const wm = (w, size = 'nav') => `<span class="wm wm--${w.type} wm--${size}">${w.text}</span>`;
const tag = (w) => `<p class="tag"><b>${w.n}</b> ${w.name}</p>`;
const LINKS = '<nav class="links"><span>Cities</span><span>Rankings</span><span>Find</span><span>How to read it</span></nav>';

const mast = (w, theme) => `
  <figure class="setting">${tag(w)}<div class="scroll"><div class="strip strip--${theme}" style="background-image:url(${theme === 'day' ? bg['day-wide'] : bg['night-wide']})">
    <div class="mast mast--${theme}"><span class="home">${svg(theme === 'day' ? DAY : NIGHT, { size: 34 })}${wm(w)}</span>${LINKS}</div>
  </div></div></figure>`;
const phone = (w) => `
  <figure class="setting">${tag(w)}<div class="phone" style="background-image:url(${bg['night-phone']})">
    <div class="mast mast--night mast--phone"><span class="home">${svg(NIGHT, { size: 32 })}${wm(w, 'phone')}</span><span class="menu">Menu</span></div>
  </div></figure>`;
const large = (w) => `<figure class="setting">${tag(w)}<div class="large">${svg(NIGHT, { size: 120 })}${wm(w, 'large')}</div></figure>`;

// Measured from the geometry, so the sheet states what the mark is, not what it was meant to be.
const facts = Object.fromEntries(
  Object.keys(CUTS).map((cut) => {
    const L = layout(cut);
    const ink = [
      [L.solid[0][0] - L.cap, L.solid[0][1] + L.cap],
      [L.dashes[0][0] - L.cap, L.dashes.at(-1)[1] + L.cap],
      [L.dots[0] - L.inset, L.dots.at(-1) + L.inset],
    ].map(([a, b]) => b - a);
    return [cut, { arcs: ink.map((d) => d.toFixed(1)), gap: (L.gapDeg).toFixed(1), k: L.k }];
  }),
);
const same = (cut) => new Set(facts[cut].arcs).size === 1;
if (!['tile', 'mark', 'big'].every(same)) throw new Error('the three arcs are not the same length');
const px16 = (u) => ((u * 16) / 48).toFixed(1);
const t = facts.tile;

const tabs = `
  <div class="tabs">
    <div class="tabbar tabbar--light"><span class="tab">${tile({ size: 16 })}<span>New York · Our City Health</span></span><span class="tab tab--off">${tile({ size: 16 })}<span>London · Our City Health</span></span></div>
    <div class="tabbar tabbar--dark"><span class="tab">${tile({ size: 16 })}<span>New York · Our City Health</span></span><span class="tab tab--off">${tile({ size: 16 })}<span>London · Our City Health</span></span></div>
  </div>
  <div class="icons">
    <figure><canvas class="zoom" width="16" height="16" data-icon="16"></canvas><figcaption>16 px, each pixel shown 8×</figcaption></figure>
    <figure>${tile({ size: 16 })}<figcaption>16 px</figcaption></figure>
    <figure>${tile({ size: 32 })}<figcaption>32 px</figcaption></figure>
    <figure class="on-light">${tile({ size: 32 })}${tile({ size: 16 })}<figcaption>On a light tab strip</figcaption></figure>
  </div>`;

const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The ring: pick a wordmark</title>
<meta name="claude:search" content="A proof sheet for one logo, a ring of three arcs (solid, dashed, dotted) round a point of light, refined so the arcs are equal. It shows the favicon at 16 and 32 pixels with a zoomed pixel view, then four wordmarks side by side in a night masthead, a phone header across from Menu, and a light page.">
<style>
/* VOICE a designer's proof sheet: calm, exact, every mark at the size it will be seen
   IDEA the printer's proof for one mark: the same four wordmarks in each place it will live
   PICTURE the masthead itself on the night globe, four times over, then phone and day page
   COLOUR the site's own night #05070d, white, sodium #ffb23f, search blue #5b9bf0; day paper #f3f6fa and ink
   TYPE Noto Serif Display (the site's headline serif) + Archivo (the site's sans)
   LAYOUT one column to 1240 px; masthead strips full width; phones two by two, one column under 860 px */
@font-face{font-family:"OCH Serif";src:url(${serif}) format("woff2-variations");font-weight:100 900;font-stretch:62.5% 100%}
@font-face{font-family:"OCH Sans";src:url(${sans}) format("woff2-variations");font-weight:100 900;font-stretch:62% 125%}
:root{color-scheme:dark;--night:#05070d;--ink:#fff;--ink2:#b3bccf;--ink3:#8690a7;--rule:rgb(255 255 255 / .14);--day:#f3f6fa;--dayink:#0c1524;--sodium:#ffb23f}
*{box-sizing:border-box;min-width:0}
html,body{background:var(--night);color:var(--ink)}
body{margin:0;font:17px/1.55 "OCH Sans",system-ui,sans-serif;font-stretch:100%;-webkit-font-smoothing:antialiased;overflow-x:clip}
.page{max-width:1272px;margin:0 auto;padding:clamp(28px,4vw,56px) max(16px,env(safe-area-inset-left))}
.top{display:grid;grid-template-columns:auto minmax(0,1fr);gap:clamp(20px,4vw,48px);align-items:center}
.top svg{display:block;width:clamp(96px,16vw,168px);height:auto}
h1{font:340 clamp(44px,7vw,84px)/0.92 "OCH Serif",serif;font-stretch:62.5%;letter-spacing:-.02em;margin:0 0 16px}
.lead{max-width:44rem;color:var(--ink2);margin:0}
.lead b{color:var(--ink);font-weight:550}
.jump{display:flex;flex-wrap:wrap;gap:10px 22px;margin:20px 0 0;padding:0;list-style:none}
.jump a{color:var(--ink);text-decoration:underline;text-underline-offset:.25em;text-decoration-thickness:1px}
section{border-top:1px solid var(--rule);margin-top:52px;padding-top:36px}
h2{font:360 clamp(32px,4.2vw,48px)/1.02 "OCH Serif",serif;font-stretch:66%;letter-spacing:-.015em;margin:0 0 10px}
section > p{margin:0 0 6px;max-width:46rem;color:var(--ink2)}
section > p b{color:var(--ink);font-weight:550}
.setting{margin:26px 0 0}
.tag{margin:0 0 8px;font:500 13px/1.3 "OCH Sans",sans-serif;font-stretch:112%;color:var(--ink3)}
.tag b{display:inline-grid;place-items:center;width:20px;height:20px;margin-right:6px;border-radius:50%;background:var(--ink);color:var(--night);font-weight:650;font-stretch:100%}
.scroll{overflow-x:auto}
.strip{position:relative;width:100%;min-width:760px;height:96px;background-size:1240px auto;background-position:0 0;background-repeat:no-repeat;background-color:var(--night);border-radius:2px}
.strip--day{height:80px;background-color:var(--day)}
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
.wm--serif.wm--large{font-weight:340;font-stretch:62.5%;font-size:clamp(34px,4.4vw,58px);letter-spacing:-.02em}
.wm--sans.wm--large{font-weight:520;font-stretch:118%;font-size:clamp(18px,2.2vw,28px);letter-spacing:.035em}
.phones{display:grid;grid-template-columns:repeat(2,390px);gap:0 40px}
.phone{position:relative;width:390px;height:92px;background-size:390px auto;background-repeat:no-repeat;background-color:var(--night);border-radius:2px}
.mast--phone{padding:0 16px;height:64px}
.menu{font-size:16px}
.tabs{display:grid;gap:10px;max-width:640px;margin-top:18px}
.tabbar{display:flex;gap:2px;overflow:hidden;padding:6px 8px 0;height:40px;border-radius:2px;font:400 12px/1 system-ui,-apple-system,"Segoe UI",sans-serif}
.tabbar--light{background:#dee1e6;color:#1f1f1f}
.tabbar--dark{background:#1f1f1f;color:#e3e3e3}
.tab{display:flex;align-items:center;gap:8px;padding:0 14px;flex:0 1 240px;border-radius:8px 8px 0 0;white-space:nowrap;overflow:hidden}
.tab svg{flex:none}
.tabbar--light .tab{background:#fff}
.tabbar--dark .tab{background:#3c3c3c}
.tabbar .tab--off{background:none}
.icons{display:flex;flex-wrap:wrap;gap:22px 28px;align-items:flex-end;margin-top:20px}
.icons figure{margin:0;display:flex;flex-direction:column;align-items:flex-start;gap:8px}
.icons figcaption{font-size:13px;color:var(--ink3)}
.icons .on-light{flex-direction:row;flex-wrap:wrap;align-items:center;gap:10px;background:#fff;padding:10px 12px;border-radius:2px}
.icons .on-light figcaption{color:#5f6368;flex-basis:100%}
.zoom{width:128px;height:128px;image-rendering:pixelated;display:block}
.large{display:flex;flex-wrap:nowrap;align-items:center;gap:16px 28px;padding:26px clamp(18px,3vw,40px);background:radial-gradient(120% 140% at 15% 0%,#0b1026 0,var(--night) 70%);border-radius:2px}
.large svg{flex:none;width:clamp(64px,8vw,104px);height:auto}
.larges{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px}
.measure{font-variant-numeric:tabular-nums}
.now{display:inline-flex;align-items:center;gap:10px;color:var(--ink3);font-size:15px}
@media (max-width:860px){.phones,.larges{grid-template-columns:minmax(0,1fr)}.phone{width:100%;max-width:390px}}
@media (max-width:600px){.top{grid-template-columns:minmax(0,1fr)}.large{flex-wrap:wrap}}
</style>
</head>
<body>
<main class="page">
  <div class="top">
    ${svg(NIGHT, { size: 168, title: 'The ring' })}
    <div>
      <h1>The ring</h1>
      <p class="lead">Direction A, refined. <b>Pick one of the four wordmarks</b> (reply with its number); nothing goes into the site until you do.</p>
      <ul class="jump"><li><a href="#tab">At 16 px</a></li><li><a href="#night">Night masthead</a></li><li><a href="#phone">Phone</a></li><li><a href="#day">Light page</a></li><li><a href="#large">Large</a></li><li><a href="#pick">My pick</a></li></ul>
    </div>
  </div>

  <section id="what">
    <h2>What changed</h2>
    <p class="measure"><b>The three arcs are the same length and the three gaps the same width,</b> by construction: each arc covers ${facts.mark.arcs[0]}° of the circle from its first ink to its last, with ${facts.mark.gap}° between arcs (in the masthead cut). Before, the solid arc ran longer than the other two because of its round ends, and the dash pattern stopped wherever it fell.</p>
    <p class="measure"><b>A cut drawn for 16 px.</b> The favicon has a ${px16(t.k.w)} px stroke, two dashes and three dots, ${px16(t.k.gap)} px gaps between the arcs and a ${px16(t.k.core * 2)} px light, so each piece stays apart. From 32 px up the dashed arc has three dashes and the dotted arc five dots.</p>
  </section>

  <section id="tab">
    <h2>At 16 px</h2>
    <p>Browser tabs at real size, then the 16 px icon blown up so its pixels can be judged.</p>
    ${tabs}
  </section>

  <section id="night">
    <h2>Masthead on the front door</h2>
    <p>At real size: a 34 px mark beside each wordmark.</p>
    ${WORDS.map((w) => mast(w, 'night')).join('')}
  </section>

  <section id="phone">
    <h2>Phone, across from Menu</h2>
    <p>A 390 px wide phone.</p>
    <div class="phones">${WORDS.map(phone).join('')}</div>
  </section>

  <section id="day">
    <h2>On a light page</h2>
    <p>New York's page, in the day colours of the voices.</p>
    ${WORDS.map((w) => mast(w, 'day')).join('')}
  </section>

  <section id="large">
    <h2>Large</h2>
    <div class="larges">${WORDS.map(large).join('')}</div>
  </section>

  <section id="pick">
    <h2>My pick</h2>
    <p><b>2, the headline serif as three words: Our City Health.</b> It reads as a name rather than a product, which suits a free public page, and it is the same serif as the front door's one big line, so the masthead and the headline belong together. Three words also fit the phone with room to spare.</p>
    <p>The case for 3 or 4: the sans is quieter and lines up with the menu links, so the mark carries the colour. The case against 1: run together in the serif, the capitals C and H do the work of spaces and the name is slower to read at 25 px.</p>
    <p class="now">The mark until now, for comparison: <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="24" height="24" aria-hidden="true">${stacked(NIGHT)}</svg></p>
  </section>
</main>
<script>
{
  const icon = ${JSON.stringify(tile({ size: 16 }))};
  for (const c of document.querySelectorAll('canvas[data-icon]')) {
    const img = new Image();
    img.onload = () => { const x = c.getContext('2d'); x.clearRect(0, 0, 16, 16); x.drawImage(img, 0, 0, 16, 16); };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(icon);
  }
}
</script>
</body>
</html>
`;
writeFileSync(outFile, html);
console.log(`wrote ${outFile} (${(html.length / 1024).toFixed(0)} KB) and 4 SVG files in ${svgDir}`);
