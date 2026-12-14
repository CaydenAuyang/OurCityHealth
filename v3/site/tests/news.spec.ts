import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { formatNumber, placesBeside } from '../src/lib/format';
import { FROZEN, listed as hasPage, officialShown } from './state';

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
  area?: string | null;
  gate?: { passes: boolean; checks: Check[] };
}
interface City {
  id: string;
  name: string;
  voices: { official: Voice; news: Voice; search: Voice };
}
const read = (name: string) => JSON.parse(readFileSync(new URL(`../../data/${name}`, import.meta.url), 'utf8'));
const CITIES: City[] = read('cities.json').cities;
/** The cities with a page: all of them in preview; once the gates are frozen, those with a voice published. */
const LISTED: City[] = CITIES.filter(hasPage);
const METHODS = read('methods.json');
const STATUS: { cities: Record<string, { search?: { published: boolean; failed_checks: string[] } }> } = read('status.json');
const ISSUES: { id: string; name: string }[] = METHODS.issues;
const aboutCity = (c: City) => c.voices.news.gate?.checks.find((k) => k.id === 'about_city');

/** Shown for their news alone: news published, and no official or search figures at all. */
const NEWS_ONLY = CITIES.filter((c) => c.voices.news.published && !c.voices.official.issues_with_data.length && !c.voices.search.issues_with_data.length);
/** News collected, sampled, and found to be too little about the city. */
const NEWS_FAILED = LISTED.filter((c) => {
  const a = aboutCity(c);
  return !c.voices.news.published && !!a && !a.passes && typeof a.measured === 'number';
});
/** News collected, and every check it has not passed has yet to be run: nothing measured has failed. */
const NEWS_UNRUN = LISTED.filter((c) => {
  const failed = (c.voices.news.gate?.checks ?? []).filter((k) => !k.passes);
  return !c.voices.news.published && failed.length > 0 && failed.every((k) => k.measured == null);
});
/**
 * News collected, and a check other than the about-the-city one failed on a measured result: too
 * few outlets in some month, or too few stories in a typical month (cities.json voices.news.gate).
 */
const failedOn = (c: City, id: string) => !!c.voices.news.gate?.checks.some((k) => k.id === id && !k.passes && k.measured != null);
const NEWS_THIN = LISTED.filter((c) => !c.voices.news.published && !NEWS_FAILED.includes(c) && (c.voices.news.gate?.checks ?? []).some((k) => !k.passes && k.measured != null));
/** What such a city's page says, by the checks that failed. The words follow the Methods page's. */
const THIN = (c: City) => {
  const outlets = failedOn(c, 'outlets');
  const stories = failedOn(c, 'items');
  return outlets && stories
    ? 'Too few local outlets were present in some months, and too few stories were collected in a typical month.'
    : outlets
      ? 'Too few local outlets were present in some months.'
      : stories
        ? 'Too few stories were collected in a typical month.'
        : `${c.name}’s news coverage did not pass one of our checks.`;
};
/** No news shown, and no about-the-city result to speak of. */
const NEWS_SILENT = LISTED.filter((c) => !c.voices.news.published && !NEWS_FAILED.includes(c));

const text = (page: Page, selector: string) => page.locator(selector).first().evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim());
const issueName = (id: string) => ISSUES.find((i) => i.id === id)!.name;
const NOTE = (c: City) => `Not shown. ${c.name}’s news coverage did not pass the about-the-city check. Why that happens.`;

// Which check hides an issue's news line, read from the data the way the gate decides it: labels
// that did not reach the agreement mark, or a line that does not hold on the steady outlets.
interface Steady {
  agrees?: boolean;
  rolling_corr?: number | null;
  same_direction?: boolean | null;
}
const steadyOf = (c: City, id: string): Steady | undefined => read(`validation/${c.id}.json`).consistency?.stable_panel?.issues?.[id];
const cause = (c: City, id: string): 'labels' | 'steady' | 'checks' =>
  !read(`news/${c.id}.json`).categories[id].validation.passes ? 'labels' : steadyOf(c, id)?.agrees === false ? 'steady' : 'checks';
const STEADY = 'The line does not read the same when only the outlets present in nearly every month are counted';
const LABELS = 'The labels for this issue did not pass our agreement check here';
const WHY = { steady: STEADY, labels: LABELS, checks: 'This voice has not passed the publishing checks for this city' };
/** The city page's words for a cause, for one issue or several. */
const causeWords = (kind: string, many: boolean, c: City) =>
  kind === 'steady'
    ? `${many ? 'the line for each' : 'its line'} does not read the same when only the outlets present in nearly every month are counted`
    : kind === 'labels'
      ? `the labels for ${many ? 'them' : 'it'} did not pass our agreement check`
      : `news about ${many ? 'them' : 'it'} did not pass a check in ${c.name}`;
const listed = (names: string[]) => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`);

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
        expect(await stave.locator('.att--news').evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).toMatch(/^News Counted across \d+ local outlets(: .+?)?(, \d+ of which rarely covers? any of the nine issues)?\.$/);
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
      // The score begins where the news begins, and a twelve-month average has no point before its first year is nearly over: the key says so.
      expect(key).toMatch(/Each point is the average of the twelve months ending there, so each line starts late in its first year\./);
      if (hidden.length) {
        // The issues with no line are listed by the check that hid them, so the reader need not
        // open each page to find the same sentence.
        const groups: { kind: string; ids: string[] }[] = [];
        for (const id of hidden) {
          const kind = cause(c, id);
          const g = groups.find((x) => x.kind === kind);
          if (g) g.ids.push(id);
          else groups.push({ kind, ids: [id] });
        }
        const said = groups.map((g, k) => `${k === 0 ? 'No line here for' : 'Nor for'} ${listed(g.ids.map((id) => issueName(id).toLowerCase()))}: ${causeWords(g.kind, g.ids.length > 1, c)}.`).join(' ');
        expect(await text(page, '[data-no-line]')).toBe(groups.some((g) => g.kind === 'checks') ? `${said} Each page says which.` : said);
        await expect(page.locator('[data-no-line] a')).toHaveCount(hidden.length);
      }
      // Each voice has its own entry under what each voice covers, with or without figures.
      expect(await page.locator('.colophon dl dt').allTextContents()).toEqual(['Official', 'News', 'Search']);
      const entries = (await page.locator('.colophon dl dd').allTextContents()).map((t) => t.replace(/\s+/g, ' ').trim());
      expect(entries[0]).toBe('No official figures for this city yet.');
      expect(entries[1]).toMatch(/^\d+ local outlets\b/);
      expect(entries[2]).toBe('No search figures for this city yet.');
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
        // The cause is the check the data says hid it, in words that say what the check found and no more.
        expect(await text(page, '.ihead__says')).toMatch(new RegExp(`^News about [a-z ]+ is not shown for ${c.name}\\. ${WHY[cause(c, id)]}\\. How news is checked\\.$`));
        // One link in the sentence: the way back to the city is the crumb above the title.
        await expect(page.locator('.ihead__says a')).toHaveCount(1);
        await expect(page.locator(`.crumbs a[href$="/${c.id}/"]`)).toHaveText(c.name);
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
        // The page has no room to describe the check, so it links to where the check is described.
        await page.locator('[data-bare-check]').click();
        await expect(page).toHaveURL(/\/methods\/#news-checks$/);
        await expect(page.locator('#news-checks')).toBeInViewport();
        await expect(page.locator('#news-checks')).toHaveText('Local news');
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
      // What the page says of search is an entry of its own, not a line that runs on from the note.
      const colophon = /<section class="colophon"[^>]*>(.*?)<\/section>/s.exec(html)![1];
      const entries = [...colophon.matchAll(/<dt[^>]*>(.*?)<\/dt>\s*<dd[^>]*>(.*?)<\/dd>/gs)].map((m) => [m[1], m[2]].map((t) => t.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim()));
      expect(entries.map((e) => e[0]), c.id).toEqual(['Official', 'News', 'Search']);
      // A city with no search figures says so. Once the gates are frozen, one whose searches were
      // collected and hidden by a check says why instead (the launch fixes' last round: Riga).
      if (!c.voices.search.area) {
        const s = STATUS.cities[c.id]?.search;
        if (FROZEN && s && !s.published && s.failed_checks.length) expect(entries[2][1], c.id).toMatch(/^Not shown\. .+ How searches are checked\.$/);
        else expect(entries[2][1], c.id).toBe('No search figures for this city yet.');
      }
    }
  });

  test('a city with no about-the-city result does not claim one', async ({ request }) => {
    test.setTimeout(120000);
    for (const c of NEWS_SILENT.filter((x) => !x.voices.news.gate || aboutCity(x)?.measured == null)) {
      const html = await (await request.get(`/${c.id}/`)).text();
      expect(html, c.id).not.toMatch(/data-news-note|about-the-city check/);
      // News has its own entry there too. Where no check has failed on a result, it says only that there are no figures.
      if (!NEWS_THIN.includes(c)) expect(html, c.id).toMatch(/News<\/dt>\s*<dd[^>]*>No news figures for this city yet\.<\/dd>/);
    }
  });

  // The status page marks these cities' news "Hidden: a check failed". Their own page used to say
  // "No news figures for this city yet.", as if nothing had been collected.
  test('every city whose news failed a counted check says which, once, and links to where the checks are described', async ({ request }) => {
    test.setTimeout(120000);
    for (const c of NEWS_THIN) {
      const html = await (await request.get(`/${c.id}/`)).text();
      expect(html.match(/data-news-thin/g)?.length, c.id).toBe(1);
      const line = /<dd data-news-thin[^>]*>(.*?)<\/dd>/s.exec(html)![1];
      expect(line.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim(), c.id).toBe(`Not shown. ${THIN(c)} How news is checked.`);
      expect(line, c.id).toMatch(/href="[^"]*\/methods\/#news-checks"/);
      expect(html, c.id).not.toMatch(/voice--news/);
      expect(html, c.id).not.toMatch(/No news figures for this city yet\.|No news or search figures for this city yet\./);
      // The line gives no figure: the marks are on the Methods page it links to.
      expect(line.replace(/<[^>]+>/g, ''), c.id).not.toMatch(/\d/);
    }
  });

  test('the status page and each city page agree on news that a check hides', async ({ page, request }) => {
    test.setTimeout(180000);
    await page.goto('/status/');
    const hidden = await page.locator('.st-table tbody tr').evaluateAll((rows) =>
      rows.filter((r) => r.querySelectorAll('td')[r.querySelectorAll('td').length - 2]?.querySelector('.st--hidden')).map((r) => r.querySelector('th a')!.getAttribute('href')!.replace(/\/$/, '').split('/').pop()!),
    );
    expect(hidden.length).toBeGreaterThan(0);
    for (const c of LISTED) {
      const html = await (await request.get(`/${c.id}/`)).text();
      const entry = /News<\/dt>\s*<dd[^>]*>(.*?)<\/dd>/s.exec(html)![1].replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
      expect(entry.startsWith('Not shown.'), `${c.id}: ${entry}`).toBe(hidden.includes(c.id));
    }
  });

  test('the line for a counted check lands on the paragraph that describes the checks', async ({ page }) => {
    const c = NEWS_THIN.find((x) => officialShown(x).length > 0) ?? NEWS_THIN[0];
    test.skip(!c, 'no city in the data failed a counted news check');
    await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
    const line = page.locator('.colophon [data-news-thin]');
    expect(await line.evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).toBe(`Not shown. ${THIN(c)} How news is checked.`);
    await line.locator('a').click();
    await expect(page).toHaveURL(/\/methods\/#news-checks$/);
    await expect(page.locator('#news-checks')).toBeInViewport();
  });

  test('an issue page of a city whose news failed a counted check says the same, with the same link', async ({ page }) => {
    // An issue whose official figure is on the pages, so the page is the issue's own and not the plain one.
    const c = NEWS_THIN.find((x) => officialShown(x).length > 0 && !x.voices.search.issues_with_data.length);
    test.skip(!c, 'no such city in the data');
    await page.goto(`/${c!.id}/${officialShown(c!)[0]}/`, { waitUntil: 'networkidle' });
    const main = await text(page, 'main');
    expect(main).toContain(`News is not shown. ${THIN(c!)} How news is checked.`);
    expect(main).not.toMatch(/No news or search figures for this city yet\.|No news figures for this city yet\./);
    await expect(page.locator('main a[data-news-thin-link]')).toHaveCount(1);
    await expect(page.locator('main a[data-news-thin-link]')).toHaveAttribute('href', /\/methods\/#news-checks$/);
  });

  test('the note reads as one line under what each voice covers, and its link lands on the reason', async ({ page }) => {
    const c = NEWS_FAILED.find((x) => officialShown(x).length > 0)!;
    await page.goto(`/${c.id}/`, { waitUntil: 'networkidle' });
    const note = page.locator('.colophon [data-news-note]');
    expect(await note.evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).toBe(NOTE(c));
    await note.locator('a').click();
    await expect(page).toHaveURL(/\/limits\/#about-the-city$/);
    await expect(page.locator('#about-the-city')).toBeInViewport();
  });

  test('an issue page of such a city says the same, with the same link', async ({ page }) => {
    const c = NEWS_FAILED.find((x) => officialShown(x).length > 0 && !x.voices.search.issues_with_data.length && !x.voices.news.issues_with_data.length)!;
    await page.goto(`/${c.id}/${officialShown(c)[0]}/`, { waitUntil: 'networkidle' });
    const main = await text(page, 'main');
    expect(main).toContain(`News is not shown. ${c.name}’s news coverage did not pass the about-the-city check. Why that happens.`);
    await expect(page.locator('main a[href$="/limits/#about-the-city"]')).toHaveCount(1);
  });

  test('the status page lists failed news as hidden by a failed check: not as no figures, and not as a check still open', async ({ page }) => {
    await page.goto('/status/');
    // The checks on news are final ahead of the rest (methods.json gates.news.frozen). A news line
    // that failed one is hidden for good, so the grid must not say its check is still open.
    const final = METHODS.gates_frozen || METHODS.gates.news.frozen;
    // The two last cells of a row are news and search.
    const newsCell = (c: City) => page.locator('.st-table tbody tr', { has: page.locator(`th a[href$="/${c.id}/"]`) }).locator('td').nth(-2).locator('.st');
    for (const c of NEWS_FAILED.slice(0, 5)) {
      await expect(newsCell(c)).toHaveClass(final ? /st--hidden/ : /st--open/);
      await expect(newsCell(c)).toHaveText(final ? 'Hidden: a check failed' : 'Check still open');
    }
    // News that failed a counted check (too few outlets or stories) failed on a measured result too.
    const failedCount = LISTED.filter((c) => !c.voices.news.published && c.voices.news.gate?.checks.some((k) => !k.passes && k.id !== 'about_city' && k.measured != null));
    for (const c of failedCount.slice(0, 3)) await expect(newsCell(c)).toHaveClass(final ? /st--hidden/ : /st--open/);
    // A check that has not been run has not failed: where nothing measured failed, the news is not
    // shown and the grid says a check has not been run. Never "check still open", which the launch
    // checklist forbids once the gates are frozen.
    for (const c of NEWS_UNRUN) {
      await expect(newsCell(c)).toHaveClass(/st--unrun/);
      await expect(newsCell(c)).toHaveText('Not shown: a check not yet run');
    }
    if (final) for (const c of LISTED.filter((x) => x.voices.news.issues_with_data.length).slice(0, 40)) await expect(newsCell(c)).not.toHaveText('Check still open');
    // The key holds every mark the grid uses, with the same words, and no mark the grid does not use.
    const marks = (sel: string) => page.locator(sel).evaluateAll((els) => [...new Set(els.map((el) => `${[...el.classList].find((k) => k.startsWith('st--'))}: ${(el.textContent ?? '').trim()}`))].sort());
    expect(await marks('.st-key .st')).toEqual(await marks('.st-table td .st'));
  });
});

// The control that turns a reading over is shown by script. If it took its place in the line only
// then, the sentence would wrap again and jump a moment after the page loads (Lighthouse measured
// it on a news-only issue page at 412 px). Its place is kept from the first layout.
// A city with no official figures that has both news and search (Saint Petersburg after search was
// staged, 2026-12-13) draws on each issue page the voices that passed there: both side by side, or one
// in the one-voice head as in any city (design review, 2026-12-13). Before the first fix its pages
// showed neither: the page that speaks for one voice took the city as having none.
const BOTH_NO_OFFICIAL = CITIES.filter((c) => !c.voices.official.issues_with_data.length && c.voices.news.issues_with_data.length && c.voices.search.issues_with_data.length);
for (const c of BOTH_NO_OFFICIAL) {
  test(`/${c.id}/ with news and search but no official figures draws both on its issue pages`, async ({ page }) => {
    for (const id of new Set([...c.voices.news.issues_published, ...c.voices.search.issues_published])) {
      await page.goto(`/${c.id}/${id}/`);
      await expect(page.locator('.ihead--bare'), id).toHaveCount(0);
      const news = c.voices.news.issues_published.includes(id);
      const search = c.voices.search.issues_published.includes(id);
      if (news && search) {
        await expect(page.locator('.att .mark--news'), id).toHaveCount(1);
        await expect(page.locator('.att .mark--search'), id).toHaveCount(1);
        await expect(page.locator('#news-how'), id).toHaveCount(1);
        await expect(page.locator('#search-how'), id).toHaveCount(1);
      } else {
        const kind = news ? 'news' : 'search';
        await expect(page.locator(`.ihead__says [data-lone="${kind}"]`), id).toHaveCount(1);
        await expect(page.locator(`#${kind}-how`), id).toHaveCount(1);
        await expect(page.locator('.att'), id).toHaveCount(0);
      }
    }
  });
}

// Each of those pages is named for the voices it draws, and its description promises no other: where
// search is not shown for an issue the page is "Transport in the news", as a page voiced by one voice is.
for (const c of BOTH_NO_OFFICIAL) {
  test(`/${c.id}/ names each issue page for the voices it draws there`, async ({ page }) => {
    for (const { id } of ISSUES) {
      const res = await page.goto(`/${c.id}/${id}/`);
      if (!res || res.status() === 404) continue;
      const drawn = async (kind: 'news' | 'search') => (await page.locator(`.att:has(.mark--${kind}) .say--att:not(.say--none), .ihead__says [data-lone="${kind}"]`).count()) > 0;
      const news = await drawn('news');
      const search = await drawn('search');
      const h1 = (await text(page, 'h1')).toLowerCase();
      const about = (await page.locator('meta[name="description"]').getAttribute('content')) ?? '';
      expect(h1.includes('in the news'), `${id}: title names news`).toBe(news);
      expect(h1.includes('in search'), `${id}: title names search`).toBe(search);
      expect(about.includes('how much of the local news was about it'), `${id}: description promises news`).toBe(news);
      expect(about.includes('how much people searched about it'), `${id}: description promises search`).toBe(search);
    }
  });
}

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
    expect(words.startsWith(`News is shown for a city only where at least ${line}% of its stories are about the city itself, estimated from a checked sample weighted to the city’s mix of outlets, and ${pull.cities_passing_about_city} of the ${pull.cities_checked} cities checked so far reached that. `)).toBe(true);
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
    for (const t of off) expect(t.replace(/\s+/g, ' ').trim()).toMatch(new RegExp(`^News Not shown\\. (${STEADY}|${LABELS})\\.$`));
    // The old sentence said more than the check found: most of these lines are nearly the same line.
    expect(await text(page, 'main')).not.toMatch(/depends too much/);
  });

  // The check that hides most unpublished lines compares the line with the same line from the
  // steady outlets. Its sentence says what the check found, and the back of the sentence describes
  // that check and what it measured here, not how stories are labelled.
  test('a line hidden by the steady-outlets check says what the check found, and how we know describes that check', async ({ page }) => {
    const min: number = METHODS.gates.news.stable_panel.min_rolling_corr;
    const share: number = METHODS.gates.news.stable_panel.min_months_share;
    const cases = CITIES.filter((c) => c.voices.news.published && c.voices.official.issues_with_data.length).flatMap((c) =>
      // Pages with an official figure set the news row under it; a page without one that draws only search is voiced by search alone.
      c.voices.news.issues_with_data.filter((id) => c.voices.official.issues_with_data.includes(id) && !c.voices.news.issues_published.includes(id) && cause(c, id) === 'steady' && typeof steadyOf(c, id)?.rolling_corr === 'number').map((id) => ({ c, id, st: steadyOf(c, id)! })),
    );
    expect(cases.length).toBeGreaterThan(0);
    // One page for each way the check can fail, as far as the data has them.
    const kind = (st: Steady) => `${st.rolling_corr! >= min ? 'close' : 'apart'}/${st.same_direction ? 'same' : 'differ'}`;
    const picked = [...new Map(cases.map((x) => [kind(x.st), x])).values()];
    for (const { c, id, st } of picked) {
      await page.goto(`/${c.id}/${id}/`, { waitUntil: 'networkidle' });
      const att = page.locator('.att', { has: page.locator('.mark--news') });
      expect((await att.locator('.say').evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim())).replace(/ How we know$/, ''), `${c.id}/${id}`).toBe(`Not shown. ${STEADY}.`);
      await att.locator('.say [data-turn-go]').click();
      const how = await text(page, '#news-how');
      expect(how, `${c.id}/${id}`).not.toMatch(/Each month we take the stories|language model/);
      const corr = formatNumber(st.rolling_corr!, placesBeside(st.rolling_corr!, min));
      const measured = ` (a correlation of ${corr}, where we ask for ${formatNumber(min, 1)})`;
      const found =
        st.rolling_corr! >= min
          ? `Here they rise and fall together closely${measured}, but they do not say the same about the latest year.`
          : `Here they do not rise and fall together closely enough${measured}${st.same_direction ? '.' : ', and they do not say the same about the latest year.'}`;
      expect(how, `${c.id}/${id}`).toContain(
        `We draw this line twice: once from every outlet on the panel, and once from only the outlets present in at least ${formatNumber(share * 100, 0)}% of months. It is shown where the two rise and fall together and say the same about the latest year: up, down or no change. ${found}`,
      );
      // The figures are the stored ones.
      await expect(page.locator('#news-how [data-trace$="/rolling_corr"]')).toHaveAttribute('data-trace', `validation/${c.id}.json#/consistency/stable_panel/issues/${id}/rolling_corr`);
      await expect(page.locator('#news-how [data-trace$="/min_rolling_corr"]')).toHaveCount(1);
      await page.locator('#news-how [data-turn-go]').click();
      await expect(att.locator('.say [data-turn-go]')).toBeVisible();
    }
  });

  // Cayden, 2026-12-12: "How we know" states the sample size behind each language group, so a
  // group scored on few stories (Tunis's English group) is seen for what it is. It is read from
  // the data for every city whose news is shown, whichever cities those are.
  for (const c of CITIES.filter((x) => x.voices.news.published)) {
    test(`/${c.id}/ how we know states the sample behind each language group`, async ({ page }) => {
      const v = read(`validation/${c.id}.json`);
      const by: Record<string, { n_items: number; decides?: boolean; categories: Record<string, { kappa: number | null }> }> = v.consistency.by_language;
      const groups = Object.entries(by)
        .map(([lang, g]) => ({ lang, n: g.n_items, decides: g.decides !== false }))
        .sort((a, b) => Number(a.lang === 'other') - Number(b.lang === 'other') || b.n - a.n || a.lang.localeCompare(b.lang));
      expect(groups.length).toBeGreaterThan(0);
      // The groups make up the sample: the page states both, so they have to add up.
      expect(groups.reduce((sum, g) => sum + g.n, 0)).toBe(v.sample.n_items);
      const inWords = (g: { lang: string; n: number }) => (g.lang === 'other' ? (g.n === 1 ? 'another language' : 'other languages') : new Intl.DisplayNames(['en'], { type: 'language' }).of(g.lang)!);
      for (const g of groups) expect(inWords(g), g.lang).not.toBe(g.lang === 'other' ? '' : g.lang);

      const id = c.voices.news.issues_published[0];
      await page.goto(`/${c.id}/${id}/`, { waitUntil: 'networkidle' });
      // A page with no official figure that draws news alone is voiced by news, in any city.
      const lone = !c.voices.official.issues_with_data.includes(id) && !c.voices.search.issues_published.includes(id);
      const front = lone ? page.locator('.ihead__says .say') : page.locator('.att', { has: page.locator('.mark--news') }).locator('.say');
      await front.locator('[data-turn-go]').click();
      const how = await text(page, '#news-how');
      const total = formatNumber(v.sample.n_items, 0);
      const said =
        groups.length === 1
          ? `The models checked ${total} stories here${groups[0].lang === 'other' ? '' : `, all in ${inWords(groups[0])}`}.`
          : `The models checked ${total} stories here: ${listed(groups.map((g) => `${formatNumber(g.n, 0)} in ${inWords(g)}`))}.`;
      expect(how).toContain(said);
      // Each count is the stored one.
      await expect(page.locator(`#news-how [data-trace="validation/${c.id}.json#/sample/n_items"]`)).toHaveText(total);
      // With one group the total is that group's count, said once.
      if (groups.length > 1) for (const g of groups) await expect(page.locator(`#news-how [data-trace="validation/${c.id}.json#/consistency/by_language/${g.lang}/n_items"]`)).toHaveText(formatNumber(g.n, 0));

      // The agreement figure is the lowest among the groups large enough to decide, and the page says whose it is.
      const cat = read(`news/${c.id}.json`).categories[id].validation;
      const deciding = groups.filter((g) => g.decides);
      const aside = groups.filter((g) => !g.decides);
      if (typeof cat.kappa === 'number' && cat.kappa_retest == null) {
        expect(cat.kappa).toBeCloseTo(Math.min(...deciding.map((g) => by[g.lang].categories[id].kappa ?? NaN)), 6);
        const k = formatNumber(cat.kappa, 2);
        const scale = 'on a scale where one is full agreement.';
        const agreement =
          deciding.length > 1
            ? `Agreement is worked out for ${listed(deciding.map(inWords))} separately, and the ${deciding.length === 2 ? 'lower' : 'lowest'} for this issue is ${k} ${scale}`
            : aside.length
              ? `Agreement is worked out on the stories in ${inWords(deciding[0])}, and for this issue it is ${k} ${scale}`
              : `Their agreement for this issue here is ${k} ${scale}`;
        expect(how).toContain(aside.length ? `${agreement} Other languages have too few stories in the city’s news to decide.` : agreement);
      }
      // Turned over, the words are inside the window: the reader can read them and get back.
      const back = page.locator(`#news-how [data-turn-go]`).last();
      await expect(back).toBeInViewport();
    });
  }

  test('a figure shown beside a mark keeps enough places to stay on its own side of it', () => {
    expect(placesBeside(0.9338, 0.8)).toBe(2);
    expect(placesBeside(0.394, 0.8)).toBe(2);
    // 0.7987 fails a mark of 0.8 and must not be shown as 0.80.
    expect(placesBeside(0.7987, 0.8)).toBe(3);
    expect(formatNumber(0.7987, placesBeside(0.7987, 0.8))).toBe('0.799');
    expect(placesBeside(0.79996, 0.8)).toBe(5);
    // 0.9984 is not the same line and must not be shown as 1.00.
    expect(formatNumber(0.9984, placesBeside(0.9984, 0.8))).toBe('0.998');
    expect(placesBeside(1, 0.8)).toBe(2);
    expect(placesBeside(0.8, 0.8)).toBe(2);
  });

  test('the methods pages state the steady-outlets check and that news checks are final', async ({ page }) => {
    await page.goto('/methods/');
    expect(await text(page, 'main')).toMatch(/An issue.s line also has to read the same when only the outlets present in at least \d+% of months are counted/);
    await page.goto('/methods/technical/');
    expect(await text(page, '#gates-h + div, section[aria-labelledby="gates-h"]')).toMatch(/outlets present in at least \d+% of months/);
    if (!METHODS.gates_frozen && METHODS.gates.news.frozen) expect(await text(page, 'main')).toMatch(/The news thresholds are frozen already/);
  });

  // Number audit, final rerun (F13): the technical page's table of checks called the 85% a plain
  // share of the checked sample. It is estimated from the sample weighted to the city's mix of
  // outlets, as Methods and Limits say; on a plain count San Antonio's sample is 81.9%.
  test('the technical page says the about-the-city share is weighted to the mix of outlets', async ({ page }) => {
    await page.goto('/methods/technical/');
    const row = await text(page, 'tr:has(th:text-is("News")):has(td:has-text("about the city"))');
    expect(row).toMatch(/weighted to the city.s mix of outlets/);
    expect(row).not.toMatch(/Share of a checked sample about the city/);
  });
});
