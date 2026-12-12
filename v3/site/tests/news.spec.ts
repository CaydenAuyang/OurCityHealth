import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

// News for every city that passes the news gate: a page for a city shown for its news alone,
// the one-line note where a city's news failed the about-the-city check, and the limits page's
// account of why. Which cities those are is read from the data, never listed here, so the checks
// follow the gate results.
interface Check {
  id: string;
  passes: boolean;
  measured?: unknown;
}
interface Voice {
  published: boolean;
  issues_published: string[];
  issues_with_data: string[];
  gate?: { passes: boolean; checks: Check[] };
}
interface City {
  id: string;
  name: string;
  voices: { official: Voice; news: Voice; search: Voice };
}
const read = (name: string) => JSON.parse(readFileSync(new URL(`../../data/${name}`, import.meta.url), 'utf8'));
const CITIES: City[] = read('cities.json').cities;
const METHODS = read('methods.json');
const ISSUES: { id: string; name: string }[] = METHODS.issues;
const aboutCity = (c: City) => c.voices.news.gate?.checks.find((k) => k.id === 'about_city');

/** Shown for their news alone: news published, and no official or search figures at all. */
const NEWS_ONLY = CITIES.filter((c) => c.voices.news.published && !c.voices.official.issues_with_data.length && !c.voices.search.issues_with_data.length);
/** News collected, sampled, and found to be too little about the city. */
const NEWS_FAILED = CITIES.filter((c) => {
  const a = aboutCity(c);
  return !c.voices.news.published && !!a && !a.passes && typeof a.measured === 'number';
});
/** No news shown, and no about-the-city result to speak of. */
const NEWS_SILENT = CITIES.filter((c) => !c.voices.news.published && !NEWS_FAILED.includes(c));

const text = (page: Page, selector: string) => page.locator(selector).first().evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim());
const issueName = (id: string) => ISSUES.find((i) => i.id === id)!.name;
const NOTE = (c: City) => `Not shown. ${c.name}’s news coverage did not pass the about-the-city check. Why that happens.`;

test('the data has cities of each kind for these checks to stand on', () => {
  expect(NEWS_ONLY.length).toBeGreaterThan(0);
  expect(NEWS_FAILED.length).toBeGreaterThan(0);
  expect(NEWS_SILENT.length).toBeGreaterThan(0);
});

for (const c of NEWS_ONLY) {
  const shown = c.voices.news.issues_published;
  const hidden = ISSUES.map((i) => i.id).filter((i) => !shown.includes(i));
  test.describe(`/${c.id}/ news only`, () => {
    test('the head draws one news line and says which issue it is', async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', (e) => errors.push(e.message));
      await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
      await expect(page.locator('h1')).toHaveText(c.name);
      const what = await text(page, '.cityhead__what');
      expect(what).toMatch(/^This line is [a-z ]+: local news\.$/);
      // The issue named is one the gate publishes, and the line is the news line alone.
      expect(shown.map((i) => issueName(i).toLowerCase())).toContain(what.replace(/^This line is /, '').replace(/: local news\.$/, ''));
      await expect(page.locator('.cityhead path.voice--news')).toHaveCount(1);
      await expect(page.locator('.cityhead path.voice--official')).toHaveCount(0);
      await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', `${c.name}: what local news covers, issue by issue.`);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
      expect(errors).toEqual([]);
    });

    test('a stave for each issue the gate publishes, each read by its news figure', async ({ page }) => {
      await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
      const staves = page.locator('.score--open .stave');
      await expect(staves).toHaveCount(shown.length);
      for (const id of shown) {
        const stave = page.locator(`.stave[data-stave="${id}"]`);
        await expect(stave.locator('.stave__title a')).toHaveText(`${issueName(id)} in the news`);
        await expect(stave.locator('.stave__title a')).toHaveAttribute('href', new RegExp(`/${c.id}/${id}/$`));
        // The reading is the line's own measure: the share over the latest twelve months, traced to the news file.
        const reading = stave.locator('.reading');
        expect((await reading.evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim()))).toMatch(/^\d+\.\d% of local stories were about [a-z ]+ in the year to [A-Z][a-z]+ \d{4}, (about the same as the year before|(up|down) from \d+\.\d% the year before)\.$/);
        await expect(reading.locator('.reading__fig [data-trace]')).toHaveAttribute('data-trace', new RegExp(`^news/${c.id}\\.json#/categories/${id}/facts/mean_latest_12m$`));
        // The side says what the line is counted from, not the figure a second time.
        expect(await stave.locator('.att--news').evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).toMatch(/^News Counted across \d+ local outlets(: .+)?\.$/);
        await expect(stave.locator('path.voice--official')).toHaveCount(0);
      }
      // The score begins where the news begins, so no stave is half empty.
      expect(await page.locator('.score__axis-in span').first().textContent()).toBe('2020');
    });

    test('the key and the colophon speak of news alone, and nothing is called open', async ({ page }) => {
      await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
      const key = await text(page, '.key');
      expect(key).toMatch(shown.length === 1 ? /It is one line: local news\./ : /Each is one line: local news\./);
      expect(key).not.toMatch(/official figure/);
      expect(key).toMatch(/It says how much was covered, not how the city is doing\./);
      if (hidden.length) expect(key).toMatch(new RegExp(`No line here for .+: news about (it|them) did not pass a check in ${c.name}\\. Each page says which\\.`));
      const colophon = await text(page, '.colophon');
      expect(colophon).toContain('No official or search figures for this city yet.');
      expect(colophon).toMatch(/News\s*\d+ local outlets/);
      // The checks on news are final: no "preview" and no "check still open" on a page that shows only news.
      expect(await text(page, 'main')).not.toMatch(/Preview\.|still open/i);
      await expect(page.locator('[data-news-note]')).toHaveCount(0);
    });

    test('an issue page is read by the news figure, which turns over to say how we know', async ({ page }) => {
      const id = shown[0];
      await page.goto(`/${c.id}/${id}/`, { waitUntil: 'networkidle' });
      await expect(page.locator('h1')).toHaveText(`${issueName(id)} in the news`);
      const say = page.locator('.ihead__says .say');
      await expect(say.locator('.say__fig [data-trace]')).toHaveAttribute('data-trace', `news/${c.id}.json#/categories/${id}/facts/mean_latest_12m`);
      await expect(page.locator('.ihead__line path.voice--news')).toHaveCount(1);
      // One voice, said once: no Attention block repeating the figure, and the chart is named for what it shows.
      await expect(page.locator('#att-h')).toHaveCount(0);
      await expect(page.locator('#chart-h')).toHaveText('Coverage over time');
      expect(await page.locator('.table thead th').allTextContents()).toEqual(['Month', 'News, % of local stories']);
      await expect(page.locator('[data-voice-note]')).toHaveCount(1);
      await expect(page.locator('[data-voice-note="news"]')).toHaveCount(1);
      const main = await text(page, 'main');
      expect(main).not.toMatch(/official figure|No official measure|still open/i);
      expect(main).toContain('No search figures for this city yet.');
      // The reading turns over, and comes back.
      await say.locator('[data-turn-go]').click();
      await expect(page.locator('#news-how')).toContainText('Each month we take the stories from the local outlet panel');
      await expect(page.locator('#news-how')).toContainText('three independent models');
      // The second check, against publishers' own sections, is claimed only where a story here could be matched to one.
      const matched = (read(`validation/${c.id}.json`).reference_sections?.n_with_section ?? 0) > 0;
      const how = await text(page, '#news-how');
      expect(/checked by three independent models and against publishers’ own sections\./.test(how)).toBe(matched);
      expect(/no story here could be matched to one\./.test(how)).toBe(!matched);
      await page.locator('#news-how [data-turn-go]').click();
      await expect(say.locator('[data-turn-go]')).toBeVisible();
    });

    if (hidden.length) {
      test('an issue whose news did not pass says so first and draws nothing', async ({ page }) => {
        const id = hidden[0];
        await page.goto(`/${c.id}/${id}/`, { waitUntil: 'networkidle' });
        // Named for the issue alone: the page does not promise news it does not draw.
        await expect(page.locator('h1')).toHaveText(issueName(id));
        // One sentence with the cause, as an issue with no figures has in any city: no other block on the page.
        expect(await text(page, '.ihead__says')).toMatch(
          new RegExp(`^News about [a-z ]+ is not shown for ${c.name}\\. (The line depends too much on which outlets published in a given month|The labels for this issue did not pass our agreement check here)\\. Back to ${c.name}$`),
        );
        await expect(page.locator('main h2')).toHaveCount(0);
        await expect(page.locator('.chart')).toHaveCount(0);
        await expect(page.locator('.ihead__line')).toHaveCount(0);
        await expect(page.locator('main [data-trace^="news/"][data-trace*="/share/"]')).toHaveCount(0);
        // What a search result or a shared link says about the page: no figures promised that the page does not draw.
        for (const sel of ['meta[name="description"]', 'meta[property="og:description"]']) {
          const said = await page.locator(sel).getAttribute('content');
          expect(said, sel).not.toMatch(/how much|month by month/);
          expect(said, sel).toBe(`${issueName(id)} in ${c.name}: news about it is not shown here.`);
        }
      });
    }
  });
}

test.describe('news that did not pass', () => {
  test('every city whose news failed the about-the-city check says so once, links to the reason, and draws no news', async ({ request }) => {
    test.setTimeout(120000);
    for (const c of NEWS_FAILED) {
      const html = await (await request.get(`/${c.id}/`)).text();
      expect(html.match(/data-news-note/g)?.length, c.id).toBe(1);
      const note = /<dd data-news-note[^>]*>(.*?)<\/dd>/s.exec(html)![1];
      expect(note.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim(), c.id).toBe(NOTE(c));
      expect(note, c.id).toMatch(/href="[^"]*\/limits\/#about-the-city"/);
      expect(html, c.id).not.toMatch(/voice--news/);
      expect(html, c.id).not.toContain('No news or search figures for this city yet.');
    }
  });

  test('a city with no about-the-city result does not claim one', async ({ request }) => {
    test.setTimeout(120000);
    for (const c of NEWS_SILENT.filter((x) => !x.voices.news.gate || aboutCity(x)?.measured == null)) {
      const html = await (await request.get(`/${c.id}/`)).text();
      expect(html, c.id).not.toMatch(/data-news-note|about-the-city check/);
    }
  });

  test('the note reads as one line under what each voice covers, and its link lands on the reason', async ({ page }) => {
    const c = NEWS_FAILED.find((x) => x.voices.official.issues_with_data.length > 0)!;
    await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
    const note = page.locator('.colophon [data-news-note]');
    expect(await note.evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).toBe(NOTE(c));
    await note.locator('a').click();
    await expect(page).toHaveURL(/\/limits\/#about-the-city$/);
    await expect(page.locator('#about-the-city')).toBeInViewport();
  });

  test('an issue page of such a city says the same, with the same link', async ({ page }) => {
    const c = NEWS_FAILED.find((x) => x.voices.official.issues_with_data.length > 0 && !x.voices.search.issues_with_data.length && !x.voices.news.issues_with_data.length)!;
    await page.goto(`/${c.id}/${c.voices.official.issues_with_data[0]}/`, { waitUntil: 'networkidle' });
    const main = await text(page, 'main');
    expect(main).toContain(`News is not shown. ${c.name}’s news coverage did not pass the about-the-city check. Why that happens.`);
    await expect(page.locator('main a[href$="/limits/#about-the-city"]')).toHaveCount(1);
  });

  test('the status page lists failed news as hidden by a failed check: not as no figures, and not as a check still open', async ({ page }) => {
    await page.goto('/status/');
    // The checks on news are final ahead of the rest (methods.json gates.news.frozen). A news line
    // that failed one is hidden for good, so the grid must not say its check is still open.
    const final = METHODS.gates_frozen || METHODS.gates.news.frozen;
    for (const c of NEWS_FAILED.slice(0, 5)) {
      const row = page.locator('.st-table tbody tr', { has: page.locator(`th a[href$="/${c.id}/"]`) });
      // The two last cells are news and search.
      const cell = row.locator('td').nth(-2).locator('.st');
      await expect(cell).toHaveClass(final ? /st--hidden/ : /st--open/);
      await expect(cell).toHaveText(final ? 'Hidden: a check failed' : 'Check still open');
    }
    // Every mark the grid uses is in the key, with the same words.
    const marks = (sel: string) => page.locator(sel).evaluateAll((els) => [...new Set(els.map((el) => `${[...el.classList].find((k) => k.startsWith('st--'))}: ${(el.textContent ?? '').trim()}`))].sort());
    const keyed = await marks('.st-key .st');
    for (const used of await marks('.st-table td .st')) expect(keyed).toContain(used);
  });
});

// The control that turns a reading over is shown by script. If it took its place in the line only
// then, the sentence would wrap again and jump a moment after the page loads (Lighthouse measured
// it on a news-only issue page at 412 px). Its place is kept from the first layout.
test.describe('a reading does not move when its control appears', () => {
  const lone = NEWS_ONLY[0];
  const three = CITIES.find((c) => c.voices.official.issues_with_data.length && c.voices.news.published)!;
  const pages = [`/${lone.id}/${lone.voices.news.issues_published[0]}/`, `/${three.id}/${three.voices.official.issues_with_data[0]}/`];
  for (const path of pages) {
    for (const [width, height] of [[412, 823], [390, 660], [360, 672], [1440, 900]]) {
      test(`${path} at ${width} by ${height}`, async ({ page }) => {
        await page.setViewportSize({ width, height });
        await page.goto(path, { waitUntil: 'networkidle' });
        const front = page.locator('.ihead__says [data-turn-front]').first();
        await expect(front.locator('[data-turn-go]')).toBeVisible();
        // Where each line of the sentence sits, without the control's own box.
        const lines = () =>
          front.evaluate((el) => {
            const say = el.querySelector('.say:last-of-type')!;
            const range = document.createRange();
            range.setStart(say, 0);
            range.setEndBefore(say.querySelector('[data-turn-go]')!);
            const box = el.getBoundingClientRect();
            return {
              face: [Math.round(box.top + scrollY), Math.round(box.height)],
              lines: [...range.getClientRects()].filter((r) => r.width > 1).map((r) => [Math.round(r.left), Math.round(r.top + scrollY), Math.round(r.width)]),
            };
          });
        const shown = await lines();
        // As the page stood before the script showed the control.
        await front.locator('[data-turn-go]').evaluate((b) => ((b as HTMLButtonElement).hidden = true));
        expect(await lines()).toEqual(shown);
      });
    }
  }
});

test.describe('/limits/ on news that is not about the city', () => {
  test('three sentences: the rule with its traced figures, then the cause, and no talk of a fix', async ({ page }) => {
    await page.goto('/limits/', { waitUntil: 'networkidle' });
    const item = page.locator('#about-the-city');
    const words = await item.evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim());
    const pull = METHODS.news_pull;
    const line = Math.round(METHODS.gates.news.min_share_about_city * 100);
    expect(words.startsWith(`News is shown for a city only where at least ${line}% of a checked sample of its stories is about the city itself, and ${pull.cities_passing_about_city} of the ${pull.cities_checked} cities checked so far reached that. `)).toBe(true);
    expect(words).toMatch(/a passing mention is enough/);
    // Cayden asked for the cause in two or three sentences.
    expect(words.split(/(?<=\.)\s+/).length).toBeLessThanOrEqual(3);
    // Every figure in it is read from methods.json.
    expect(await item.locator('[data-trace]').evaluateAll((els) => els.map((el) => el.getAttribute('data-trace')))).toEqual([
      'methods.json#/gates/news/min_share_about_city',
      'methods.json#/news_pull/cities_passing_about_city',
      'methods.json#/news_pull/cities_checked',
    ]);
    // Nothing about a rerun is decided: the page describes the cause and proposes no fix.
    expect(words).not.toMatch(/rerun|re-run|headline|web address|pilot|will be|soon|fix/i);
    // It says what was measured and no more: nothing on what the stories that are not about the city are about.
    expect(words).not.toMatch(/most cities|national coverage|coverage of the whole country is placed/i);
  });
});

test.describe('the checks on news are final', () => {
  test('a city with all three voices draws news only on the issues the gate publishes, and says why not on the rest', async ({ page }) => {
    const c = CITIES.find((x) => x.voices.news.published && x.voices.official.issues_with_data.length && x.voices.search.published)!;
    await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
    await expect(page.locator('.stave__open path.voice--news')).toHaveCount(c.voices.news.issues_published.length);
    for (const id of c.voices.news.issues_published) await expect(page.locator(`.stave[data-stave="${id}"] .stave__open path.voice--news`)).toHaveCount(1);
    expect(await text(page, 'main')).not.toMatch(/Checks still open:[^.]*news/);
    // An issue with news labels that passed and a line that did not hold on the steady outlets says so.
    const off = await page.locator('.att--news.is-off').allTextContents();
    expect(off.length).toBeGreaterThan(0);
    for (const t of off) expect(t.replace(/\s+/g, ' ').trim()).toMatch(/^News Not shown\. (The line depends too much on which outlets published in a given month|The labels for this issue did not pass our agreement check here)\.$/);
  });

  test('the methods pages state the steady-outlets check and that news checks are final', async ({ page }) => {
    await page.goto('/methods/');
    expect(await text(page, 'main')).toMatch(/An issue.s line also has to read the same when only the outlets present in at least \d+% of months are counted/);
    await page.goto('/methods/technical/');
    expect(await text(page, '#gates-h + div, section[aria-labelledby="gates-h"]')).toMatch(/outlets present in at least \d+% of months/);
    if (!METHODS.gates_frozen && METHODS.gates.news.frozen) expect(await text(page, 'main')).toMatch(/The news thresholds are frozen already/);
  });
});
