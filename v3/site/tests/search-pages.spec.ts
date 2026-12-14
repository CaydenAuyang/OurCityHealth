import { existsSync, readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { site } from '../src/config/site';
import { stavesElsewhere } from '../src/lib/words';

// The design review of the search build (2026-12-13, art-direction/search-pages/REVIEW.md): each
// "done when" of the fixes that went in, read against the data, never against a list of cities.
const DATA = new URL('../../data/', import.meta.url);
const read = (name: string) => JSON.parse(readFileSync(new URL(name, DATA), 'utf8'));
const has = (name: string) => existsSync(new URL(name, DATA));

interface Row {
  id: string;
  name: string;
}
const CITIES: Row[] = read('cities.json').cities;
const ISSUES: { id: string; name: string; voices: string[] }[] = read('methods.json').issues;
type Kind = 'news' | 'search';
const voice = (kind: Kind, city: string) => (has(`${kind}/${city}.json`) ? read(`${kind}/${city}.json`) : undefined);
/** A voice is drawn on an issue page when its file holds the issue and the gate published it. */
const drawn = (kind: Kind, city: string, issue: string) => voice(kind, city)?.categories?.[issue]?.published === true;
const official = (city: string, issue: string) => has(`official/${city}/${issue}.json`);
const titleOf = (html: string) => (html.match(/<title>([^<]*)<\/title>/)?.[1] ?? '').split(',')[0].trim();
const text = (html: string) =>
  html
    .replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/g, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ');

// Every issue page with no official figure, in every city.
const PAGES = CITIES.flatMap((c) => ISSUES.filter((i) => !official(c.id, i.id)).map((i) => ({ c, i })));

test('an issue page is named only for the voices it draws', async ({ request }) => {
  const wrong: string[] = [];
  let checked = 0;
  for (const { c, i } of PAGES) {
    const res = await request.get(`/${c.id}/${i.id}/`);
    if (res.status() !== 200) continue;
    const title = titleOf(await res.text());
    if (title === i.name) {
      // Named for the issue alone: it should draw nothing, or it is an official page (named for its indicator).
      if (drawn('news', c.id, i.id) || drawn('search', c.id, i.id)) wrong.push(`${c.id}/${i.id}: "${title}" hides a drawn voice`);
    } else {
      const saysNews = title.includes('in the news');
      const saysSearch = / search$/.test(title);
      if (saysNews !== drawn('news', c.id, i.id) || saysSearch !== drawn('search', c.id, i.id)) wrong.push(`${c.id}/${i.id}: "${title}"`);
    }
    checked++;
  }
  expect(checked).toBeGreaterThan(100);
  expect(wrong).toEqual([]);
});

test('"followed through attention only" is said of issues with no official measure anywhere, and no other', async ({ request }) => {
  const wrong: string[] = [];
  for (const { c, i } of PAGES) {
    for (const path of [`/${c.id}/${i.id}/`]) {
      const res = await request.get(path);
      if (res.status() !== 200) continue;
      if (text(await res.text()).includes('followed through attention only') && i.voices.includes('official')) wrong.push(path);
    }
  }
  for (const c of CITIES) {
    const res = await request.get(`/${c.id}/`);
    const t = text(await res.text());
    // On a city page the sentence sits beside the issue it is about; none but governance may carry it.
    for (const i of ISSUES.filter((x) => x.voices.includes('official'))) {
      const at = t.indexOf(`${i.name} No official measure. This issue is followed through attention only.`);
      if (at >= 0) wrong.push(`/${c.id}/ ${i.id}`);
    }
  }
  expect(wrong).toEqual([]);
});

test('an issue page with nothing to draw in a city with official figures is the plain page', async ({ page }) => {
  const plain = PAGES.find(({ c, i }) => showsOfficial(c.id) && i.voices.includes('official') && voice('search', c.id)?.categories?.[i.id] && !drawn('search', c.id, i.id) && !drawn('news', c.id, i.id));
  expect(plain, 'a city with official figures and a hidden search set').toBeTruthy();
  const { c, i } = plain!;
  await page.goto(`/${c.id}/${i.id}/`);
  await expect(page).toHaveTitle(new RegExp(`^${i.name}, `));
  await expect(page.locator('.ihead__says')).toContainText(`No official figures for`);
  await expect(page.locator('#att-h')).toHaveCount(0);
});
// The city shows an official figure on some issue. With the gates open a series that fails a check is
// still drawn, with a note. Once they are frozen it is hidden, and a city whose every series is late
// has no official figure to show (break pass, 2026-12-13: Adana after the freeze).
function showsOfficial(city: string) {
  const status = read('status.json');
  const rows = Object.values((status.cities[city]?.official ?? {}) as Record<string, { published: boolean; freshness: unknown }>);
  return rows.some((o) => (status.gates_frozen ? o.published : o.freshness != null));
}

test('no page says too few people searched: the hidden sets state the rule that hid them', async ({ request }) => {
  const sparse = CITIES.filter((c) => {
    const s = voice('search', c.id);
    return s && Object.values(s.categories as Record<string, { sparse: boolean }>).some((x) => x.sparse);
  });
  expect(sparse.length).toBeGreaterThan(0);
  for (const c of sparse.slice(0, 12)) {
    const t = text(await (await request.get(`/${c.id}/`)).text());
    expect(t, c.id).not.toContain('too few people searched');
    expect(t, c.id).not.toContain('Too few searches');
  }
  // An issue page that says its searches are not shown gives the rule. The plain page, with nothing
  // drawn in a city that shows official figures, does not speak of searches, so which pages say it
  // changes when the gates are frozen and late official series hide (break pass, 2026-12-13).
  // Where search as a whole is not shown for the city (London: its figures cover England), the page gives that cause instead.
  let stated = 0;
  for (const c of sparse.filter((x) => voice('search', x.id).published).slice(0, 12)) {
    const s = voice('search', c.id);
    for (const [issue, x] of Object.entries(s.categories as Record<string, { sparse: boolean }>)) {
      if (!x.sparse) continue;
      const res = await request.get(`/${c.id}/${issue}/`);
      if (res.status() !== 200) continue;
      const t = text(await res.text());
      const rule = t.includes('read zero in more than one month in ten, counted from the month Google’s data for this area starts');
      if (/Searches about [^.]* are not shown|Search Not shown/.test(t)) expect(rule, `${c.id}/${issue}`).toBe(true);
      stated += Number(rule);
    }
  }
  expect(stated).toBeGreaterThan(0);
});

test('the Status page dates searches by their newest download', async ({ page }) => {
  const newest = CITIES.filter((c) => has(`search/${c.id}.json`))
    .map((c) => read(`search/${c.id}.json`).method.retrieved_between[1] as string)
    .sort()
    .at(-1)!;
  expect(read('status.json').refresh.voices.search.last_updated).toBe(newest);
  await page.goto('/status/');
  const [y, m, d] = newest.split('-').map(Number);
  const words = new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  await expect(page.locator('tr', { hasText: 'Searches' }).first()).toContainText(words);
});

test('a search card names where the searches come from, not outlets', async ({ request }) => {
  const lone = PAGES.filter(({ c, i }) => drawn('search', c.id, i.id) && !drawn('news', c.id, i.id)).slice(0, 20);
  expect(lone.length).toBeGreaterThan(0);
  for (const { c, i } of lone) {
    const t = text(await (await request.get(`/${c.id}/${i.id}/`)).text());
    expect(t, `${c.id}/${i.id}`).toContain('Where the searches come from');
    expect(t, `${c.id}/${i.id}`).not.toContain('The outlets counted');
  }
});

test('the alignment page gives its key first and lists every city it holds, each a jump to its table', async ({ page }) => {
  await page.goto('/alignment/');
  const links = page.locator('nav.al-jump a');
  const n = await links.count();
  expect(n).toBeGreaterThan(3);
  const sections = await page.locator('section[id]').evaluateAll((els) => els.map((e) => e.id).filter((id) => !id.endsWith('-h')));
  const hrefs = await links.evaluateAll((els) => els.map((e) => (e as HTMLAnchorElement).hash.slice(1)));
  for (const h of hrefs) expect(sections, h).toContain(h);
  const keyTop = await page.locator('#key-h').evaluate((e) => e.getBoundingClientRect().top + window.scrollY);
  const firstCity = await page.locator(`#${hrefs[0]}`).evaluate((e) => e.getBoundingClientRect().top + window.scrollY);
  expect(keyTop).toBeLessThan(firstCity);
});

// The launch wording check of the number audit (2026-12-13): every sentence true with today's data.
test.describe('launch wording', () => {
  test('Status never calls a news check that has not run "still open", and gives it a key of its own', async ({ page }) => {
    await page.goto('/status/');
    const unrun = CITIES.filter((c) => {
      const n = voice('news', c.id);
      return n && !n.published && n.gate?.checks?.some((k: { passes: boolean }) => !k.passes) && !n.gate.checks.some((k: { passes: boolean; measured?: unknown }) => !k.passes && k.measured != null);
    });
    const newsCell = (id: string) => page.locator('.st-table tbody tr', { has: page.locator(`th a[href$="/${id}/"]`) }).locator('td').nth(-2).locator('.st');
    for (const c of unrun) await expect(newsCell(c.id)).toHaveText('Not shown: a check not yet run');
    if (unrun.length) await expect(page.locator('.st-key .st--unrun')).toHaveText('Not shown: a check not yet run');
  });

  test('a city whose checked sample left out some outlets names them where the check is described', async ({ request }) => {
    const left = CITIES.filter((c) => {
      const n = voice('news', c.id);
      const by = has(`validation/${c.id}.json`) ? read(`validation/${c.id}.json`).sample?.by_outlet : undefined;
      return n?.published && by && n.panel.outlets.some((o: { id: string }) => !(by[o.id] > 0));
    });
    for (const c of left) {
      const n = voice('news', c.id);
      const by = read(`validation/${c.id}.json`).sample.by_outlet;
      const missing = n.panel.outlets.filter((o: { id: string }) => !(by[o.id] > 0)).map((o: { name: string }) => o.name);
      const page = text(await (await request.get(`/${c.id}/`)).text());
      for (const name of missing) expect(page, c.id).toContain(name);
      expect(page, c.id).toContain('. The sample checked for whether stories are about the city holds none from');
    }
  });

  test('an issue page describes only the voices it draws, and the limits page says the terms were drafted by a model', async ({ request }) => {
    for (const c of CITIES.slice(0, 40)) {
      for (const i of ISSUES) {
        const res = await request.get(`/${c.id}/${i.id}/`);
        if (!res.ok()) continue;
        const desc = (await res.text()).match(/<meta name="description" content="([^"]*)"/)?.[1] ?? '';
        if (!drawn('news', c.id, i.id)) expect(desc, `${c.id}/${i.id}`).not.toContain('local news coverage');
        if (!drawn('search', c.id, i.id)) expect(desc, `${c.id}/${i.id}`).not.toContain('search interest');
      }
    }
    const limits = text(await (await request.get('/limits/')).text());
    expect(limits).toContain('drafted with a language model');
    expect(limits).not.toContain('averages several downloads');
    for (const p of ['/methods/', '/about/']) expect(text(await (await request.get(p)).text())).not.toContain('before any city was scored');
  });
});

// The break pass on the launch fixes (2026-12-13). Each sentence below was false, or said more
// than a data file holds, in some state of today's data: with the gates open or frozen.
test.describe('launch wording, break pass', () => {
  const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];

  test("the front door's story counts the staves its city's page draws", async ({ request }) => {
    // Once the gates are frozen New York's Education has no line, so its page draws eight staves, not nine.
    const front = await (await request.get('/')).text();
    const said = text(front)
      .replace(/&#39;/g, "'")
      .match(/(\w+) staves like this one make (.+?)'s score/);
    expect(said, 'the story names its city and counts its staves').not.toBeNull();
    const city = CITIES.find((c) => c.name === said![2]);
    expect(city, said![2]).toBeDefined();
    const staves = new Set((await (await request.get(`/${city!.id}/`)).text()).match(/data-stave="[^"]+"/g) ?? []).size;
    expect(WORDS.indexOf(said![1].toLowerCase()), `${city!.name}'s page draws ${staves} staves`).toBe(staves);
    // The small score beside the words has a row for each stave, the open one included, and no empty row.
    expect((front.match(/class="story__row[ "]/g) ?? []).length + 1).toBe(staves);
  });

  test('the story compares its city with the others only as far as the stave counts go', async ({ request }) => {
    // "Most cities have fewer" when more than half do. Otherwise "as many or fewer" only while no city has more.
    expect(stavesElsewhere(8, [1, 2, 3, 8, 9])).toBe('Most cities have fewer');
    expect(stavesElsewhere(4, [1, 2, 4, 4, 4])).toBe('Other cities have as many or fewer');
    expect(stavesElsewhere(4, [1, 2, 4, 8, 9])).toBe('Other cities have more or fewer');
    // And the front door says what the city pages draw: the staves are counted on every city page that is there.
    const counts: number[] = [];
    let mine = -1;
    const front = text(await (await request.get('/')).text()).replace(/&#39;/g, "'");
    const named = front.match(/staves like this one make (.+?)'s score\. ([^,.]+), each with only the voices that passed\./);
    expect(named, 'the story sets its city beside the others').not.toBeNull();
    for (const c of CITIES) {
      const res = await request.get(`/${c.id}/`);
      if (res.status() !== 200) continue;
      const n = new Set((await res.text()).match(/data-stave="[^"]+"/g) ?? []).size;
      counts.push(n);
      if (c.name === named![1]) mine = n;
    }
    expect(mine, named![1]).toBeGreaterThan(0);
    expect(named![2]).toBe(stavesElsewhere(mine, counts));
  });

  test('a page for an issue with no official measure never says official figures are yet to come', async ({ request }) => {
    // Governance is followed through attention only, in every city: "No official figures for governance in … yet" promises a measure that is not planned.
    const wrong: string[] = [];
    for (const c of CITIES) {
      for (const i of ISSUES.filter((x) => !x.voices.includes('official'))) {
        const res = await request.get(`/${c.id}/${i.id}/`);
        if (res.status() !== 200) continue;
        if (/No official figures? for /.test(text(await res.text()))) wrong.push(`/${c.id}/${i.id}/`);
      }
    }
    expect(wrong).toEqual([]);
  });

  test('outlets with no story in the checked sample are named for that, and for no cause the data does not hold', async ({ request }) => {
    // sample.by_outlet counts each outlet's stories in the sample. It does not say why an outlet has
    // none: a page that could not be read is one way, the order of the draw is another.
    let seen = 0;
    for (const c of CITIES) {
      const n = voice('news', c.id);
      const by = has(`validation/${c.id}.json`) ? read(`validation/${c.id}.json`).sample?.by_outlet : undefined;
      if (!n || !by || !n.panel.outlets.some((o: { id?: string }) => o.id && !(by[o.id] > 0))) continue;
      for (const path of [`/${c.id}/`, ...ISSUES.map((i) => `/${c.id}/${i.id}/`)]) {
        const res = await request.get(path);
        if (res.status() !== 200) continue;
        const html = await res.text();
        if (!html.includes('data-unread')) continue;
        seen += 1;
        const t = text(html);
        expect(t, path).not.toMatch(/could be read for that sample|could read none from/);
        // On the city page the sentence follows the count of outlets, as a sentence of its own.
        expect(t, path).not.toMatch(/local outlets? The /);
      }
    }
    expect(seen).toBeGreaterThan(0);
  });
});

// Design rescore of PR 64 (2026-12-13): the story's last step grew and pushed "Choose a city" onto
// the small score's year labels. The link's box has to clear the labels by 24px at these sizes,
// down to a 320 by 568 phone (recheck, 2026-12-13). Break pass of PR 68: a phone wider than 23rem
// with a short window kept the tight layout: an iPhone SE in Safari with its bars shown (375 by 548)
// cleared the labels by 1px, a small Android phone in Chrome (360 by 560) by 23px, 375 by 600 by 15px.
test.describe('the front door story ends clear of its year labels', () => {
  for (const [w, h] of [[320, 568], [360, 640], [390, 660], [1100, 600], [1366, 657], [390, 745], [1280, 720], [375, 548], [360, 560], [375, 600], [414, 640]] as const) {
    test(`at ${w} by ${h}`, async ({ page }) => {
      await page.setViewportSize({ width: w, height: h });
      await page.goto('/', { waitUntil: 'networkidle' });
      await page.evaluate(() => {
        const s = document.querySelector<HTMLElement>('[data-story]')!;
        window.scrollTo(0, s.offsetTop + s.offsetHeight - innerHeight - 4);
      });
      await expect(page.locator('[data-step="all"]')).toHaveClass(/is-on/);
      await page.waitForTimeout(600);
      const gap = await page.evaluate(() => {
        const go = document.querySelector('[data-step="all"] .story__go')!.getBoundingClientRect();
        const ticks = [...document.querySelectorAll('.story__axis span')].map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0 && r.height > 0);
        return Math.min(...ticks.map((r) => r.top)) - go.bottom;
      });
      expect(gap).toBeGreaterThanOrEqual(24);
    });
  }
});

// Rescore of PR 64 (2026-12-13): the smaller points.
test.describe('rescore of the launch fixes', () => {
  test('an issue page where both voices are hidden gives both causes in one paragraph with one link', async ({ request }) => {
    for (const { c, i } of PAGES) {
      const html = await (await request.get(`/${c.id}/${i.id}/`)).text();
      if (!html.includes('Neither news nor searches about')) continue;
      const paras = html.match(/<p[^>]*\sdata-bare(?=[\s>])[^>]*>[\s\S]*?<\/p>/g) ?? [];
      expect(paras.length, `${c.id}/${i.id}`).toBe(1);
      expect(((paras[0] ?? '').match(/<a\s/g) ?? []).length, `${c.id}/${i.id}`).toBe(1);
    }
  });

  test('a page voiced by one voice says why the other is not shown, where the other was collected', async ({ request }) => {
    for (const { c, i } of PAGES) {
      const kinds = (['news', 'search'] as Kind[]).filter((k) => voice(k, c.id)?.categories?.[i.id]);
      const shown = kinds.filter((k) => drawn(k, c.id, i.id));
      if (kinds.length !== 2 || shown.length !== 1) continue;
      const other = shown[0] === 'news' ? 'Searches about' : 'News about';
      expect(text(await (await request.get(`/${c.id}/${i.id}/`)).text()), `${c.id}/${i.id}`).toMatch(new RegExp(`${other} [a-z ]+ (is|are) not shown here\\.`));
    }
  });

  test('once the gates are frozen, a city whose search was collected and hidden says why on its page', async ({ request }) => {
    const status = read('status.json');
    test.skip(!status.gates_frozen, 'only after the freeze');
    for (const c of CITIES) {
      const s = status.cities[c.id]?.search;
      if (!s || s.published || !s.failed_checks.length) continue;
      const res = await request.get(`/${c.id}/`);
      if (!res.ok()) continue;
      const page = text(await res.text());
      expect(page, c.id).not.toContain('No search figures for this city yet');
      expect(page, c.id).toMatch(/Search Not shown\./);
    }
  });
});

// Cayden, 2026-12-14 (DECISIONS.md, "The search line starts where Google's data for the area
// starts"): the city page, the methods page and the limits page say where a search line starts.
test.describe('a search line starts where Google\'s data for the area starts', () => {
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const words = (month: string) => `${MONTHS[Number(month.slice(5, 7)) - 1]} ${month.slice(0, 4)}`;
  const shown = CITIES.filter((c) => voice('search', c.id)?.published);

  // Break pass, 2026-12-14. The score on a page begins in January 2015 (site.scoreWindowStart), or
  // later where a city has attention only. The first build said "The search line starts in June
  // 2004" on a page whose line starts with the score in 2015, and on pages whose first share comes
  // years after the start month because the reference set read zero. A page says the line starts
  // in a month only when the line on that page does. Otherwise it says where Google's data starts.
  const scoreStart = site.scoreWindowStart;
  /** The first month a published term set has a share: where the monthly line can begin. */
  type SearchFile = { months: string[]; method: { start: { month: string } }; categories: Record<string, { published: boolean; share: (number | null)[] }> };
  const firstShare = (s: SearchFile, issue?: string) => {
    const sets = Object.entries(s.categories).filter(([id, c]) => c.published && (!issue || id === issue));
    const at = Math.min(...sets.map(([, c]) => c.share.findIndex((v) => v !== null)).filter((i) => i >= 0));
    return s.months[at];
  };
  const lineStartsThere = (s: SearchFile, issue?: string) => s.method.start.month >= scoreStart && firstShare(s, issue) === s.method.start.month;

  test('every city page with a search line names the month Google\'s data starts, and says the line starts there only where it does', async ({ request }) => {
    expect(shown.length).toBeGreaterThan(50);
    const late = shown.filter((c) => voice('search', c.id).method.start.months_left_out > 0);
    expect(late.length).toBeGreaterThan(0);
    let line = 0;
    let before = 0;
    for (const c of shown) {
      const s = voice('search', c.id);
      const month = words(s.method.start.month);
      // The file begins at its start month: no month before it is on the page's line.
      expect(s.months[0], c.id).toBe(s.method.start.month);
      const res = await request.get(`/${c.id}/`);
      if (!res.ok()) continue;
      const html = await res.text();
      const t = text(html);
      expect(html, c.id).toContain(`data-trace="search/${c.id}.json#/method/start/month"`);
      if (lineStartsThere(s)) {
        expect(t, c.id).toContain(`The search line starts in ${month} , where Google’s data for this area starts.`);
        line++;
      } else {
        // The line on this page does not start in that month, so the page does not say it does.
        expect(t, c.id).not.toContain('The search line starts in');
        expect(t, c.id).toContain(`Google’s data for this area starts in ${month}`);
        if (s.method.start.month < scoreStart) {
          expect(t, c.id).toContain(`Google’s data for this area starts in ${month} , before the score begins.`);
          before++;
        }
      }
    }
    // Both kinds of page exist in the data: a line that starts late, and data older than the score.
    expect(line).toBeGreaterThan(0);
    expect(before).toBeGreaterThan(50);
  });

  test('an issue page that draws a search line says where Google\'s data starts, and one that draws none does not', async ({ request }) => {
    let said = 0;
    let line = 0;
    let silent = 0;
    // The cities whose line starts late first, so both sentences are read.
    const order = [...shown.filter((c) => lineStartsThere(voice('search', c.id))), ...shown].slice(0, 40);
    for (const c of order) {
      const s = voice('search', c.id);
      const month = words(s.method.start.month);
      for (const i of ISSUES) {
        const res = await request.get(`/${c.id}/${i.id}/`);
        if (!res.ok()) continue;
        const t = text(await res.text());
        if (!drawn('search', c.id, i.id)) {
          expect(t, `${c.id}/${i.id}`).not.toContain('where Google’s data for this area starts.');
          expect(t, `${c.id}/${i.id}`).not.toContain('Google’s data for this area starts in');
          silent++;
        } else if (lineStartsThere(s, i.id)) {
          expect(t, `${c.id}/${i.id}`).toContain(`The line starts in ${month} , where Google’s data for this area starts.`);
          line++;
          said++;
        } else {
          expect(t, `${c.id}/${i.id}`).not.toContain('The line starts in');
          expect(t, `${c.id}/${i.id}`).toContain(`Google’s data for this area starts in ${month}`);
          if (s.method.start.month < scoreStart) expect(t, `${c.id}/${i.id}`).toContain(`Google’s data for this area starts in ${month} , before the score begins.`);
          said++;
        }
      }
    }
    expect(said).toBeGreaterThan(50);
    expect(line).toBeGreaterThan(0);
    expect(silent).toBeGreaterThan(0);
  });

  test('the methods, technical and limits pages state the rule, with the months a city needs from the data', async ({ page }) => {
    const need = read('methods.json').gates.search.min_months_from_start;
    await page.goto('/methods/');
    const rule = page.locator('[data-search-start]');
    await expect(rule).toContainText('A search line starts where Google’s data for the area starts');
    await expect(rule).toContainText('The months before it are left out');
    await expect(rule).toContainText(`at least ${need} months of search data`);
    await expect(rule.locator('[data-trace*="min_months_from_start"]')).toHaveText(String(need));
    await page.goto('/methods/technical/');
    await expect(page.locator('tr', { hasText: 'Months of search data' })).toContainText(`at least ${need}`);
    await page.goto('/limits/');
    await expect(page.locator('[data-search-start]')).toContainText('A search line starts where Google’s data for the area starts');
    // A city page names the month Google's data starts; on most the line itself starts with the score.
    await expect(page.locator('[data-search-start]')).toContainText('Each city page says where Google’s data for its area starts.');
  });

  test('no page still says the zero months are counted over the whole Google Trends record', async ({ request }) => {
    const status = read('status.json');
    const paths = ['/methods/', '/methods/technical/', '/limits/', '/status/'];
    for (const c of CITIES) {
      const s = status.cities[c.id]?.search;
      if (s && !s.published) paths.push(`/${c.id}/`);
      const file = voice('search', c.id);
      if (!file) continue;
      for (const [issue, x] of Object.entries(file.categories as Record<string, { sparse: boolean }>)) if (x.sparse) paths.push(`/${c.id}/${issue}/`);
    }
    expect(paths.length).toBeGreaterThan(50);
    for (const path of paths) {
      const res = await request.get(path);
      if (!res.ok()) continue;
      expect(text(await res.text()), path).not.toContain('whole Google Trends record');
    }
  });
});
