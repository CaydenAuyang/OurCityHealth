import { readdirSync, readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { formatNumber, roundHalfAway } from '../src/lib/format';
import { officialNotesById } from '../src/config/voice-notes';
import { partOf } from '../src/config/places';
import { FROZEN, listed, official as officialFile, officialShown, tooOld, withALine } from './state';

// Checks on the built site (BRIEF.md section 6 and the art direction's limits): script budgets,
// keyboard paths, reduced motion, no script, and the things a reviewer found by running it.
const DOORS = ['/'];
// Every city in the data, read from it so the check follows the place list.
const CITIES: { id: string; name: string; voices: Record<'official' | 'news' | 'search', { published: boolean; issues_published: string[]; issues_with_data: string[]; gate?: { checks: { id: string; passes: boolean; measured?: unknown }[] } }> }[] = JSON.parse(
  readFileSync(new URL('../../data/cities.json', import.meta.url), 'utf8'),
).cities;
const CITY_PAGES = ['/london/', '/new-york/', '/hong-kong/'];
const cityOf = (path: string) => CITIES.find((c) => c.id === path.split('/')[1])!;
// A city with official figures only, every one of them yearly, whose economy is an unemployment
// rate and which has no housing figure: Paris while its figures are current. Read from the data,
// because a monthly refresh can hide them all (Paris's economy, the one it publishes, is past its
// expected update on 3 February 2027, and a city with nothing published has no page). Then the
// first city in the data that fits is used. The tests of this city skip only if none fits.
const officialOnly = (c: (typeof CITIES)[number]): boolean => {
  const shown = officialShown(c);
  return listed(c) && shown.length > 0 && !c.voices.news.issues_with_data?.length && !c.voices.search.issues_with_data?.length && shown.every((i) => officialFile(c.id, i)?.indicator.frequency === 'A') && shown.includes('economy') && officialFile(c.id, 'economy')?.indicator.short_title === 'Unemployment rate' && !officialFile(c.id, 'housing');
};
const OFFICIAL_CITY = CITIES.find((c) => c.id === 'paris' && officialOnly(c)) ?? CITIES.find(officialOnly);
const OFFICIAL_ONLY: string[] = OFFICIAL_CITY ? [`/${OFFICIAL_CITY.id}/`] : [];
const OFFICIAL_WHY = 'no city has yearly official figures alone this month';
// Staves with a line on each city page. London draws official figures only: its search area is
// England, and its news fails the share-about-the-city rule (83.3% against 85%), both checks
// Cayden has ruled on, so neither voice is drawn even in preview. Once the gates are frozen an
// official series that failed a check is hidden with its stave: London's transport and
// environment, New York's education, Hong Kong's safety and education, Paris's safety and
// transport (cities.json `issues_published`). Frozen, the count is read from the data and not
// written here: a series past its expected update hides itself with its stave at a monthly
// refresh (London's housing and cost of living on 3 January 2027), and the refresh runs this
// suite on the month's data before it may merge. On 2026-12-30 the data gives London 5, New
// York 8, Hong Kong 7 and Paris 1. Which issues the three cities publish, and that an issue may
// only go by the stale rule, is pinned in the pipeline (tests/test_gates_and_io.py).
const STAVES: Record<string, number> = FROZEN
  ? Object.fromEntries([...CITY_PAGES, ...OFFICIAL_ONLY].map((p) => [p, withALine(p.split('/')[1]).length]))
  : { '/london/': 7, '/new-york/': 9, '/hong-kong/': 9, '/paris/': 3 };
// City pages where news or search is drawn, so the playhead has their figures to read. Read from
// the data: Hong Kong's search comes from the study's pulls, which end in October 2026, so it is
// past its expected update on 3 February 2027 and Hong Kong is left with no attention line.
const attentionShown = (c: (typeof CITIES)[number]): boolean => (['news', 'search'] as const).some((v) => ((FROZEN ? c.voices[v].issues_published : c.voices[v].issues_with_data) ?? []).length > 0);
const WITH_ATTENTION = CITY_PAGES.filter((p) => attentionShown(cityOf(p)));
// Which pairs pass their checks, read from the data: a voice past its expected update takes its
// pairs with it (New York's and Hong Kong's search on 3 February 2027, if no new pulls have come in).
const ALIGN: { cities: Record<string, Record<string, Record<string, { published?: boolean; band?: string | null; gap_test?: { tested?: boolean; flagged?: boolean } | null } | null>>>; city_level: Record<string, Record<string, { published: boolean; band?: string | null; n_pairs?: number }>> } = JSON.parse(readFileSync(new URL('../../data/alignment.json', import.meta.url), 'utf8'));
// The pairs in the order the pages give them, and the words each pair and each reading is given
// there (src/lib/alignment.ts). Written again here, so that a test says which words belong to
// which reading in the data and does not name one reading of one month: the reading of a pair
// moves when a month's search downloads come in.
const PAIRINGS = ['news', 'search', 'news_search'] as const;
const PAIR_WORDS: Record<string, string> = { news: 'News and the official figure', search: 'Searches and the official figure', news_search: 'News and searches' };
const BAND_WORDS: Record<string, string> = { high: 'Closely together', middle: 'Together', low: 'No strong link', opposite: 'Opposite ways', unclear: 'Too uncertain' };
// What a city page says of a voice across the city's issues, by the reading in the data.
const CITY_WIDE_WORDS: Record<string, string> = { high: 'rose and fell closely with the official figures', middle: 'tended to rise when the official figures got worse', low: 'showed no strong link either way with the official figures', opposite: 'tended to fall when the official figures got worse', unclear: 'moved too uncertainly to say how they follow the official figures' };
const pairsShown = (city: string, issue: string): string[] => PAIRINGS.filter((v) => ALIGN.cities[city]?.[issue]?.[v]?.published);
const voiceShown = (city: string, voice: 'official' | 'news' | 'search'): string[] => { const v = cityOf(`/${city}/`).voices[voice]; return (voice === 'official' ? officialShown(cityOf(`/${city}/`)) : FROZEN ? v.issues_published : v.issues_with_data) ?? []; };
// The issues in the site's own order (the order of a city's staves and of a table's rows).
const ISSUE_IDS: string[] = JSON.parse(readFileSync(new URL('../../data/methods.json', import.meta.url), 'utf8')).issues.map((i: { id: string }) => i.id);
const VOICES = ['official', 'news', 'search'] as const;
const ISSUE_PAGES = ['/london/safety/', '/new-york/economy/', '/hong-kong/housing/'];
// Pages at scale (Thread 8): a short answer, a ranking, and the pages about the site.
const QUESTION_PAGES = ['/new-york/are-prices-going-up/', '/london/is-unemployment-going-up/'];
const RANKING_PAGES = ['/rankings/', '/rankings/median-rent/'];
const SITE_PAGES = ['/methods/', '/methods/technical/', '/alignment/', '/find/', '/about/', '/limits/', '/data/', '/status/', '/changelog/', '/report/', '/add-your-city/'];
const PAGES = [...DOORS, ...CITY_PAGES, ...OFFICIAL_ONLY, ...ISSUE_PAGES, ...QUESTION_PAGES, ...RANKING_PAGES, ...SITE_PAGES];

// Uncompressed bytes, which is stricter than the transfer size the budgets are written for.
const PAGE_BUDGET = 150 * 1024;
const DOOR_BUDGET = 300 * 1024;
// The cities with a page: every one in preview, and once the gates are frozen only those with a
// voice published.
const CITY_COUNT: number = CITIES.filter(listed).length;

// A city with official figures only and nothing recent enough to draw: in preview, Gaziantep
// (Ankara gained search on 2026-12-12, so it has a line). Read from the data, because once the
// gates are frozen there is none: a series that old fails the freshness check and is hidden, and
// a city with nothing published has no page. The tests of this page skip then, and a test below
// checks that no page says it.
const NO_LINE_CITIES = CITIES.filter((c) => listed(c) && !c.voices.news.issues_with_data.length && !c.voices.search.issues_with_data.length && officialShown(c).length > 0 && officialShown(c).every((i) => tooOld(c, i)));
const NO_LINE: string | undefined = NO_LINE_CITIES.length ? `/${(NO_LINE_CITIES.find((c) => c.id === 'gaziantep') ?? NO_LINE_CITIES[0]).id}/` : undefined;
const NO_LINE_WHY = 'no city is left with nothing to draw once the gates are frozen: a series too old to draw fails the freshness check';

// Issue pages whose official figures all come before the score begins and no other voice is
// followed: in preview Gaziantep's safety and Berlin's environment among them. Once the gates are
// frozen a series that old fails the freshness check and is hidden, so there are none.
const TOO_OLD_PAGES: string[] = CITIES.filter(listed).flatMap((c) =>
  officialShown(c)
    .filter((i) => tooOld(c, i) && !c.voices.news.issues_with_data?.includes(i) && !c.voices.search.issues_with_data?.includes(i))
    .map((i) => `/${c.id}/${i}/`),
);
const TOO_OLD_WHY = 'no issue page is left with only figures too old to draw once the gates are frozen: they fail the freshness check';
// A yearly official line drawn alone on the official-only city's pages: Paris's safety in
// preview; once the gates are frozen the first of safety, transport and economy it shows.
const OFFICIAL_YEARLY: string | undefined = OFFICIAL_CITY && `/${OFFICIAL_CITY.id}/${['safety', 'transport', 'economy', ...officialShown(OFFICIAL_CITY)].find((i) => officialShown(OFFICIAL_CITY).includes(i))}/`;
// A city shown for its news alone, read from the data (the gate results decide which there are):
// its page, an issue page it draws and one it does not. Their first screens are counted below.
const NEWS_ONLY_CITY = CITIES.find((c) => c.voices.news.published && !c.voices.official.issues_with_data.length && !c.voices.search.issues_with_data.length);
const NEWS_ONLY_PAGES = NEWS_ONLY_CITY
  ? [
      `/${NEWS_ONLY_CITY.id}/`,
      `/${NEWS_ONLY_CITY.id}/${NEWS_ONLY_CITY.voices.news.issues_published[0]}/`,
      ...NEWS_ONLY_CITY.voices.news.issues_with_data.filter((i) => !NEWS_ONLY_CITY.voices.news.issues_published.includes(i)).slice(0, 1).map((i) => `/${NEWS_ONLY_CITY.id}/${i}/`),
    ]
  : [];

type Probe = { __contexts: string[]; __painted: number; __glAt: number };

/** Record every canvas context a page asks for and when, before any of its script runs. */
const watchCanvas = (page: Page, opts: { noWebGL?: boolean } = {}) =>
  page.addInitScript((off) => {
    const w = window as unknown as Probe;
    w.__contexts = [];
    w.__painted = 0;
    w.__glAt = 0;
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) if (e.name === 'first-paint') w.__painted = e.startTime;
    }).observe({ type: 'paint', buffered: true });
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      w.__contexts.push(kind);
      if (kind.includes('webgl')) {
        if (!w.__glAt) w.__glAt = performance.now();
        if (off) return null;
      }
      return (original as (...a: unknown[]) => unknown).call(this, kind, ...rest);
    } as typeof original;
  }, !!opts.noWebGL);

const probe = (page: Page) =>
  page.evaluate(() => {
    const w = window as unknown as Probe;
    return { contexts: w.__contexts, painted: w.__painted, glAt: w.__glAt };
  });

/** The front door's Earth turns slowly by itself once its lights are on (tests/turn.spec.ts is
    about that). A test of the view the page opens on, or one that presses or measures where
    something stands, holds the Earth still first, as the page is with the turn switched off. */
const holdEarth = (page: Page) =>
  page.addInitScript(() => {
    (window as unknown as { ochTurn: number }).ochTurn = 0;
  });

const text = (page: Page, selector: string) => page.locator(selector).first().evaluate((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim());

for (const path of PAGES) {
  const door = DOORS.includes(path);
  test.describe(path, () => {
    test(`script under ${door ? '300' : '150'} KB`, async ({ page }) => {
      let scriptBytes = 0;
      page.on('response', async (r) => {
        if (r.request().resourceType() === 'script') scriptBytes += (await r.body()).length;
      });
      await page.goto(path, { waitUntil: 'networkidle' });
      const inline = await page.evaluate(() => [...document.querySelectorAll('script:not([src]):not([type="application/json"])')].reduce((n, s) => n + (s.textContent?.length ?? 0), 0));
      expect(scriptBytes + inline).toBeLessThan(door ? DOOR_BUDGET : PAGE_BUDGET);
    });

    test('no full Latin Extended font file is fetched', async ({ page }) => {
      // The few extended letters in city names come from a small cut (tools/subset_fonts.py).
      // If this fails, the data has a letter the cut lacks: run that tool again.
      const fonts: string[] = [];
      page.on('request', (r) => r.resourceType() === 'font' && fonts.push(r.url().split('/').pop() ?? ''));
      await page.goto(path, { waitUntil: 'networkidle' });
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(600);
      expect(fonts.length).toBeGreaterThan(0);
      expect(fonts.filter((f) => f.includes('latin-ext') || f.startsWith('och-display-ext'))).toEqual([]);
      // Nor the full Latin files: the cut ones are preloaded (tools/subset_fonts.py, rescore 5).
      expect(fonts.filter((f) => /-latin-wdth-normal/.test(f))).toEqual([]);
    });

    test('no sideways scrolling', async ({ page }) => {
      await page.goto(path);
      await page.waitForTimeout(400);
      const [doc, win] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      expect(doc).toBeLessThanOrEqual(win);
    });

    test('nothing at load comes from another origin', async ({ page, baseURL }) => {
      const foreign: string[] = [];
      page.on('request', (r) => {
        if (!r.url().startsWith(baseURL!) && !r.url().startsWith('data:') && !r.url().startsWith('blob:')) foreign.push(r.url());
      });
      await page.goto(path, { waitUntil: 'networkidle' });
      expect(foreign).toEqual([]);
    });

    test('one h1 whose text reads as words, and no script error', async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', (e) => errors.push(String(e)));
      await page.goto(path, { waitUntil: 'networkidle' });
      await expect(page.locator('h1')).toHaveCount(1);
      const words = await text(page, 'h1');
      expect(words.length).toBeGreaterThan(2);
      // Words set in separate spans still read with spaces between them.
      expect(words).not.toMatch(/[a-z,][A-Z]/);
      expect(errors).toEqual([]);
    });

    test('reduced motion: the page is simply there', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto(path, { waitUntil: 'networkidle' });
      await expect(page.locator('html')).toHaveClass(/is-ready/);
      // Nothing waits to be scrolled into view or drawn.
      await expect(page.locator('[data-reveal]:not(.is-in)')).toHaveCount(0);
      const longest = await page.evaluate(() => {
        const seconds = (v: string) => Math.max(...v.split(',').map((x) => (x.trim().endsWith('ms') ? parseFloat(x) / 1000 : parseFloat(x))));
        return Math.max(
          0,
          ...[...document.querySelectorAll('.stave__live, .stave__staff, .panel__lines, .strip__live, .rise > span, .turn, .turn__face, .arrive')].map((el) => {
            const cs = getComputedStyle(el);
            return Math.max(seconds(cs.transitionDuration), seconds(cs.animationDuration));
          }),
        );
      });
      expect(longest).toBeLessThanOrEqual(0.01);
      // Pages turn with no drawn transition.
      const turns = await page.evaluate(() => [...document.styleSheets].some((s) => [...s.cssRules].some((r) => r.cssText.startsWith('@view-transition') && !(r.parentRule instanceof CSSMediaRule))));
      expect(turns).toBe(false);
    });

    test('without script the page still reads in full', async ({ browser, baseURL }) => {
      const context = await browser.newContext({ javaScriptEnabled: false });
      const page = await context.newPage();
      await page.goto(baseURL + path);
      await expect(page.locator('h1')).toBeVisible();
      // Lines are not hidden waiting for a script to reveal them.
      const clipped = await page.locator('.stave__live, .stave__staff, .panel__lines, .strip__live').evaluateAll((els) => els.filter((el) => getComputedStyle(el).clipPath !== 'none' || getComputedStyle(el).opacity === '0').length);
      expect(clipped).toBe(0);
      // Every city can be reached.
      expect(await page.locator('#cities a[href$="/"]').count()).toBeGreaterThanOrEqual(CITY_COUNT);
      await context.close();
    });
  });
}

// ---------------------------------------------------------------------------------------------
// City pages: the open score

for (const path of [...CITY_PAGES, ...OFFICIAL_ONLY]) {
  test.describe(`${path} score`, () => {
    test('one graphic: a stave for every issue with a line, on one time axis, no cards', async ({ page }, info) => {
      await page.goto(path);
      const score = page.locator('.score--open');
      await expect(score).toHaveCount(1);
      const staves = STAVES[path];
      await expect(score.locator('.stave')).toHaveCount(staves);
      // No row stands empty. The issues without a line are named once, in the key, each a link to its page.
      await expect(score.locator('.stave__plot path.voice')).toHaveCount(staves);
      await expect(page.getByText('No figures here yet')).toHaveCount(0);
      await expect(page.locator('.key__rest a')).toHaveCount(9 - staves);
      await expect(page.locator('.card, [data-flip]')).toHaveCount(0);
      // Every row's field starts and ends at the same x: one shared axis. The open staves share one
      // axis too. On a desktop it is the rows' own; on a phone the open chart runs from the gutter to
      // the rows' right edge, so it carries its own first and last year.
      const edges = (sel: string) => score.locator(sel).evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; }));
      const rows = await edges('.stave__plot .stave__field');
      const open = await edges('.stave__open .stave__field');
      expect(rows).toHaveLength(staves);
      expect(open).toHaveLength(staves);
      expect(new Set(rows.map((e) => e.join())).size).toBe(1);
      expect(new Set(open.map((e) => e.join())).size).toBe(1);
      if (info.project.name === 'phone') {
        expect(open[0]![1]).toBe(rows[0]![1]);
        expect(open[0]![0]).toBeLessThan(rows[0]![0]);
        const years = score.locator('.stave__years').first();
        await expect(years.locator('span')).toHaveCount(2);
        expect(await years.evaluate((el) => getComputedStyle(el).display)).not.toBe('none');
      } else {
        expect(open[0]!.join()).toBe(rows[0]!.join());
        expect(await score.locator('.stave__years').first().evaluate((el) => getComputedStyle(el).display)).toBe('none');
      }
    });

    test('no WebGL on a plain load', async ({ page }) => {
      await watchCanvas(page);
      await page.goto(path, { waitUntil: 'networkidle' });
      expect((await probe(page)).contexts).toEqual([]);
    });

    test('arriving from the globe, WebGL starts after first paint and the page settles', async ({ page }) => {
      await watchCanvas(page);
      await page.addInitScript(() => {
        if (sessionStorage.getItem('test:arrived')) return;
        sessionStorage.setItem('test:arrived', '1');
        sessionStorage.setItem('och:arrive', 'dive');
        sessionStorage.setItem('och:from', '0.5000,0.4600');
      });
      await page.goto(path, { waitUntil: 'networkidle' });
      await expect(page.locator('h1')).toBeVisible();
      await page.waitForTimeout(3600);
      const { painted, glAt } = await probe(page);
      if (glAt) expect(glAt).toBeGreaterThanOrEqual(painted);
      // The settled first screen is the plain one: name and lines, with the canvas out of the way.
      await expect(page.locator('.cityhead__name')).toBeVisible();
      expect(await page.locator('.cityhead canvas').evaluateAll((els) => els.filter((el) => getComputedStyle(el).opacity !== '0' && getComputedStyle(el).display !== 'none').length)).toBe(0);
    });

    test('the system draws as far as the page has scrolled', async ({ page }) => {
      await page.goto(path, { waitUntil: 'networkidle' });
      const score = page.locator('.score--open');
      expect(await score.evaluate((el) => el.style.getPropertyValue('--draw') || '0')).toMatch(/^0(\.0+)?$/);
      await score.locator('[data-axis]').evaluate((el) => window.scrollTo(0, window.scrollY + el.getBoundingClientRect().top - window.innerHeight * 0.3));
      await expect(score.locator('.stave:not(.is-in)')).toHaveCount(0);
    });
  });
}

// A short, wide window (a small laptop with the browser's bars showing, or the preview's own frame):
// the opening between the rows held above and below still holds the measure's name, the stave drawn
// large, the figure and every note, all at one scroll position.
for (const [w, h] of [[1440, 700], [1366, 657], [1100, 600]] as const) {
  test(`/new-york/ at ${w} by ${h}: an open stave shows its chart, its figure and its notes together`, async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a wide, short window is a desktop shape');
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/new-york/', { waitUntil: 'networkidle' });
    const staves = page.locator('.score--open .stave');
    await expect(staves).toHaveCount(STAVES['/new-york/']);
    for (let i = 0; i < STAVES['/new-york/']; i++) {
      // Go to the stave as its row does: its words come to rest under its own row.
      const at = await staves.nth(i).evaluate(async (stave) => {
        stave.querySelector('.stave__reading')!.scrollIntoView({ behavior: 'instant', block: 'start' });
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
        const box = (el: Element | null | undefined) => el!.getBoundingClientRect();
        const lip = parseFloat(getComputedStyle(stave.querySelector('.stave__title')!).paddingTop) - 8;
        // The opening runs from the foot of this stave's row to the top of the next row held below it.
        const next = stave.nextElementSibling?.querySelector('.stave__plot') ?? document.querySelector('.score__end');
        return {
          id: (stave as HTMLElement).dataset.stave,
          top: box(stave.querySelector('.stave__plot')).bottom + lip,
          foot: Math.min(box(next).top - lip, innerHeight),
          title: box(stave.querySelector('.stave__title a')),
          chart: box(stave.querySelector('.stave__open')),
          words: box(stave.querySelector('.stave__now')),
        };
      });
      expect(at.title.top, `${at.id}: the name is under its row`).toBeGreaterThanOrEqual(at.top - 1);
      expect(at.chart.top, `${at.id}: the chart starts under the name`).toBeGreaterThanOrEqual(at.title.bottom - 1);
      expect(at.chart.height, `${at.id}: the chart keeps a height worth reading`).toBeGreaterThanOrEqual(120);
      expect(at.words.top, `${at.id}: the words start under the chart`).toBeGreaterThanOrEqual(at.chart.bottom - 1);
      expect(at.words.bottom, `${at.id}: the last note is above the rows held at the foot`).toBeLessThanOrEqual(at.foot + 1);
    }
  });
}

// A phone, at the heights its browser leaves the page with the bars showing. Nine rows (eight once the gates are frozen) and an
// opening that holds a chart and its words are a lot for 660 px, so the rows thin and the chart
// gives up height: every row keeps its name, and the stave being read is whole at one scroll position.
for (const [w, h] of [[390, 660], [360, 672], [412, 700], [390, 745]] as const) {
  test(`/new-york/ on a phone at ${w} by ${h}: an open stave is whole between the rows, and every row keeps its name`, async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a narrow, short screen is a phone');
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/new-york/', { waitUntil: 'networkidle' });
    const staves = page.locator('.score--open .stave');
    await expect(staves).toHaveCount(STAVES['/new-york/']);
    for (let i = 0; i < STAVES['/new-york/']; i++) {
      const at = await staves.nth(i).evaluate(async (stave) => {
        stave.querySelector('.stave__reading')!.scrollIntoView({ behavior: 'instant', block: 'start' });
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
        const box = (el: Element | null | undefined) => el!.getBoundingClientRect();
        const lip = parseFloat(getComputedStyle(stave.querySelector('.stave__title')!).paddingTop) - 8;
        const next = stave.nextElementSibling?.querySelector('.stave__plot') ?? document.querySelector('.score__end');
        const rows = [...document.querySelectorAll('.score--open .stave')].map((row) => ({
          name: box(row.querySelector('.stave__name')),
          plot: box(row.querySelector('.stave__plot')),
        }));
        return {
          id: (stave as HTMLElement).dataset.stave,
          top: box(stave.querySelector('.stave__plot')).bottom + lip,
          foot: Math.min(box(next).top - lip, innerHeight),
          title: box(stave.querySelector('.stave__title a')),
          chart: box(stave.querySelector('.stave__open')),
          words: box(stave.querySelector('.stave__now')),
          rows,
          tall: innerHeight,
        };
      });
      expect(at.title.top, `${at.id}: the name is under its row`).toBeGreaterThanOrEqual(at.top - 1);
      expect(at.chart.top, `${at.id}: the chart starts under the name`).toBeGreaterThanOrEqual(at.title.bottom - 1);
      expect(at.chart.height, `${at.id}: the chart keeps a height worth reading`).toBeGreaterThanOrEqual(80);
      expect(at.words.top, `${at.id}: the words start under the chart`).toBeGreaterThanOrEqual(at.chart.bottom - 1);
      expect(at.words.bottom, `${at.id}: the last note is above the rows held at the foot`).toBeLessThanOrEqual(at.foot + 1);
      // The rows are all on the screen, none thinner than 13 px, each name inside its own row
      // and clear of the one before.
      at.rows.forEach((row, k) => {
        expect(row.plot.top, `${at.id}: row ${k + 1} is on the screen`).toBeGreaterThanOrEqual(0);
        expect(row.plot.bottom, `${at.id}: row ${k + 1} is on the screen`).toBeLessThanOrEqual(at.tall + 1);
        expect(row.plot.height, `${at.id}: row ${k + 1} keeps a height a name fits`).toBeGreaterThanOrEqual(13);
        expect(row.name.height, `${at.id}: name ${k + 1} keeps inside its row`).toBeLessThanOrEqual(row.plot.height + 0.5);
        if (k > 0) expect(row.name.top, `${at.id}: name ${k + 1} is clear of the one before`).toBeGreaterThanOrEqual(at.rows[k - 1]!.name.bottom - 0.5);
      });
    }
  });
}

// On a phone the open stave is wider than the rows (it runs from the gutter), so a finger on it is
// read against its own width: its middle is the middle of the time axis, not a third of the way.
test('/new-york/ on a phone: a finger on the open stave reads the month under it on that stave', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'the open stave is wider than the rows on a phone');
  await page.setViewportSize({ width: 390, height: 660 });
  await page.goto('/new-york/', { waitUntil: 'networkidle' });
  const stave = page.locator('.score--open .stave').nth(1);
  await stave.evaluate(async (el) => {
    el.querySelector('.stave__reading')!.scrollIntoView({ behavior: 'instant', block: 'start' });
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  });
  const open = (await stave.locator('.stave__open .stave__field').boundingBox())!;
  const row = (await stave.locator('.stave__plot .stave__field').boundingBox())!;
  expect(open.x).toBeLessThan(row.x - 20);
  const play = () => page.locator('[style*="--play"]').first().evaluate((el) => Number((el as HTMLElement).style.getPropertyValue('--play')));
  for (const at of [0.5, 0.1, 0.9]) {
    await page.touchscreen.tap(open.x + open.width * at, open.y + open.height / 2);
    expect(Math.abs((await play()) - at), `a finger ${at * 100}% along the open stave`).toBeLessThan(0.02);
  }
});

// A finger on the score is most often a scroll on its way past. A swipe that scrolls picks no month,
// a tap on a row opens its stave with no month, and only a sideways drag (or a tap on the open stave)
// picks one. Real swipes come through Chromium's own touch events.
// Break pass of the design review's fixes. A row is 13 px tall, less than a finger: Chromium moves a
// touch to the row below (touch adjustment), so a tap on Environment opened Health. The row under
// the middle of the touch is the one opened, with the gates open or frozen.
test('/new-york/ on a phone: a tap on a row opens that row\'s stave, not the one below it', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'a finger on a phone');
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 393, height: 659 });
  await page.goto('/new-york/', { waitUntil: 'networkidle' });
  const n = await page.locator('.score--open .stave').count();
  const wrong: string[] = [];
  for (let i = 0; i < n; i++) {
    await page.evaluate(() => document.querySelectorAll('.stave__reading')[2]!.scrollIntoView({ behavior: 'instant', block: 'start' }));
    await page.waitForTimeout(400);
    const stave = page.locator('.score--open .stave').nth(i);
    const box = (await stave.locator('.stave__plot').boundingBox())!;
    if (box.y < 0 || box.y + box.height > 659) continue;
    await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2);
    // Wait for the page to stop moving, then read which stave is open.
    let last = -1;
    await expect.poll(async () => { const y = await page.evaluate(() => scrollY); const same = y === last; last = y; return same; }, { intervals: [250] }).toBe(true);
    const active = await page.locator('.score--open .stave').evaluateAll((els) => els.findIndex((el) => el.classList.contains('is-active')));
    if (active !== i) wrong.push(`row ${i} (${await stave.getAttribute('data-stave')}) opened stave ${active}`);
  }
  expect(wrong).toEqual([]);
});

test('/new-york/ on a phone: a swipe that scrolls picks no month; a sideways drag on the open stave does', async ({ page, browserName }, info) => {
  test.skip(info.project.name !== 'phone' || browserName !== 'chromium', 'real touch swipes come through Chromium only');
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 393, height: 659 });
  await page.goto('/new-york/', { waitUntil: 'networkidle' });
  const cdp = await page.context().newCDPSession(page);
  const picked = () => page.evaluate(() => { const c = document.querySelector<HTMLElement>('.score__chip'); return c && !c.hidden ? c.textContent!.trim() : ''; });
  const land = async () => {
    await page.evaluate(() => { const r = document.querySelectorAll('.stave__reading')[2]; r.scrollIntoView({ behavior: 'instant', block: 'start' }); });
    await page.waitForTimeout(500);
  };
  const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', x?: number, y?: number) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: x === undefined ? [] : [{ x, y: y! }] });
  // Where a row and an open stave lie under the finger hangs on how many lines the city's
  // readings run to, and those move when a month's search downloads come in (a longer reading
  // moved everything below it by a line on made-up January data, and five fixed heights then
  // met no open stave). So the screen is walked from the bottom up, and two swipes are made
  // on each kind of place it finds.
  const tried: string[] = [];
  const enough = () => ['row', 'open'].every((kind) => tried.filter((t) => t === kind).length >= 2);
  for (let step = 0; step < 17 && !enough(); step++) {
    const fy = 0.95 - step * 0.05;
    for (const fx of [0.2, 0.8]) {
      await land();
      const x = Math.round(393 * fx);
      const y = Math.round(659 * fy);
      const on = await page.evaluate(([x, y]) => { const el = document.elementFromPoint(x, y); return el?.closest('.stave__plot') ? 'row' : el?.closest('.stave__open') ? 'open' : ''; }, [x, y]);
      if (!on || tried.filter((t) => t === on).length >= 2) continue;
      tried.push(on);
      const top = await page.evaluate(() => scrollY);
      await touch('touchStart', x, y);
      for (let k = 1; k <= 10; k++) {
        await touch('touchMove', x + k * 0.4, Math.max(1, y - 20 * k));
        await page.waitForTimeout(16);
      }
      await touch('touchEnd');
      await page.waitForTimeout(300);
      expect(await page.evaluate(() => scrollY), `the swipe from ${fx},${fy} scrolled`).toBeGreaterThan(top);
      expect(await picked(), `a swipe from ${fx},${fy} on the ${on} picked a month`).toBe('');
    }
  }
  expect(tried).toContain('row');
  expect(tried).toContain('open');
  // A sideways drag along the open stave reads the months under the finger.
  await land();
  await page.waitForTimeout(500);
  const open = (await page.locator('.score--open .stave').nth(2).locator('.stave__open .stave__field').boundingBox())!;
  const cy = open.y + open.height / 2;
  const x0 = open.x + open.width * 0.3;
  expect(await page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('.stave__open')), [x0, cy])).toBe(true);
  await touch('touchStart', x0, cy);
  for (let k = 1; k <= 8; k++) {
    await touch('touchMove', x0 + open.width * k * 0.05, cy);
    await page.waitForTimeout(16);
  }
  expect(await picked()).not.toBe('');
  await touch('touchEnd');
  expect(await picked()).not.toBe('');
  // A tap on a row opens its stave, and picks no month.
  await page.reload({ waitUntil: 'networkidle' });
  await land();
  const row = page.locator('.score--open .stave').nth(6).locator('.stave__plot');
  const box = (await row.boundingBox())!;
  await page.touchscreen.tap(box.x + box.width * 0.5, box.y + box.height / 2);
  await expect(page.locator('.score--open .stave').nth(6)).toHaveClass(/is-active/);
  expect(await picked()).toBe('');
});

// A city with official figures only (107 of the 110). Yearly figures are points, the first
// screen says which years, and a city with nothing to draw says so and lists what there is.
test.describe('official figures only', () => {
  // The three tests of the official-only city skip when no city fits this month, each by itself:
  // the others here are of other pages (a city with no line, a page of old figures, a long table)
  // and have their own conditions.
  test('a yearly line behind the name is drawn as points, and the sentence under it says which years', async ({ page }) => {
    test.skip(!OFFICIAL_CITY, OFFICIAL_WHY);
    await page.goto(OFFICIAL_ONLY[0], { waitUntil: 'networkidle' });
    const head = page.locator('.cityhead');
    const notes = head.locator('.strip .note');
    expect(await notes.count()).toBeGreaterThanOrEqual(2);
    // The points run across the staff: the first in the left quarter of the window, the last in the right quarter.
    const xs = await notes.evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return (r.left + r.width / 2) / innerWidth; }));
    expect(Math.min(...xs)).toBeLessThan(0.25);
    expect(Math.max(...xs)).toBeGreaterThan(0.75);
    const what = await text(page, '.cityhead__what');
    expect(what).toMatch(/one point a year, \d{4} to \d{4}\.$/);
    // Each year in the sentence is a stored period, traced like every other number.
    expect(await head.locator('.cityhead__what [data-trace]').count()).toBe(2);
    // In the score the same figures are points on their rows and on the open stave.
    // The score holds the line behind the name and any others, so at least as many points.
    const behind = await notes.count();
    expect(await page.locator('.score--open .stave__plot .note').count()).toBeGreaterThanOrEqual(behind);
    expect(await page.locator('.score--open .stave__open .note').count()).toBeGreaterThanOrEqual(behind);
  });

  test('a city with no line to draw says so, shows no empty chart, and lists the figures collected', async ({ page }) => {
    test.skip(!NO_LINE, NO_LINE_WHY);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(NO_LINE!, { waitUntil: 'networkidle' });
    await expect(page.locator('h1')).toBeVisible();
    expect(await text(page, '.cityhead__what')).toMatch(/^No line to draw yet\. The newest official figure here is from \d{4}, before this score begins\.$/);
    await expect(page.locator('.score--open')).toHaveCount(0);
    await expect(page.locator('.cityhead path.voice')).toHaveCount(0);
    const sofar = page.locator('.sofar');
    await expect(sofar).toHaveCount(1);
    expect(await sofar.locator('.sofar__item').count()).toBeGreaterThanOrEqual(1);
    // Every figure listed goes to its issue page and is traced.
    for (const item of await sofar.locator('.sofar__item').all()) {
      await expect(item.locator('.sofar__title a')).toHaveAttribute('href', new RegExp(`^${NO_LINE}[a-z_]+/$`));
      expect(await item.locator('.reading [data-trace]').count()).toBeGreaterThanOrEqual(1);
    }
    await page.locator('.cityhead__down').click();
    await expect(sofar.locator('.sofar__h')).toBeInViewport();
    expect(errors).toEqual([]);
  });

  test('an issue page with a yearly line alone: its own years, a year under every point, no talk of other voices', async ({ page }) => {
    test.skip(!OFFICIAL_CITY, OFFICIAL_WHY);
    await page.goto(OFFICIAL_YEARLY!, { waitUntil: 'networkidle' });
    // The line across the head runs over its own years, with a point for each figure.
    const xs = await page.locator('.ihead__notes .note').evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return (r.left + r.width / 2) / innerWidth; }));
    expect(xs.length).toBeGreaterThanOrEqual(2);
    expect(Math.min(...xs)).toBeLessThan(0.25);
    expect(Math.max(...xs)).toBeGreaterThan(0.75);
    await expect(page.locator('#chart-h')).toHaveText('The figure over time');
    // One year on the axis for each point on the line, and the caption says what a point is.
    const points = await page.locator('.chart .panel__lines .note').count();
    expect(points).toBe(xs.length);
    const years = await page.locator('.chart__x span').allTextContents();
    expect(years.length).toBe(points);
    for (const y of years) expect(y).toMatch(/^\d{4}$/);
    expect(await text(page, '.chart__note')).toMatch(/^Each point is one year.s figure\./);
    const words = await text(page, 'main');
    expect(words).not.toMatch(/move together|twelve months|voices over time/i);
    // What the page says of news follows the data: where the city's news was collected and too
    // little of it was about the city, it says that once; otherwise that there is none yet.
    const about = OFFICIAL_CITY!.voices.news.gate?.checks.find((k) => k.id === 'about_city');
    const failed = !!about && !about.passes && typeof about.measured === 'number';
    expect(words).toContain(failed ? `News is not shown. ${OFFICIAL_CITY!.name}’s news coverage did not pass the about-the-city check. Why that happens.` : 'No news or search figures for this city yet.');
    // What it says of search is a paragraph of its own, not the tail of the one about news.
    if (failed) expect((await page.locator('main p').allTextContents()).map((t) => t.trim())).toContain('No search figures for this city yet.');
  });

  test('an issue page with no figures says so in one sentence and draws nothing', async ({ page }) => {
    test.skip(!OFFICIAL_CITY, OFFICIAL_WHY);
    await page.goto(`${OFFICIAL_ONLY[0]}housing/`, { waitUntil: 'networkidle' });
    expect(await text(page, '.ihead__says')).toBe(`No official figures for housing in ${OFFICIAL_CITY!.name} yet. Back to ${OFFICIAL_CITY!.name}`);
    await expect(page.locator('.chart')).toHaveCount(0);
    await expect(page.locator('main table')).toHaveCount(0);
    await expect(page.locator('main h2')).toHaveCount(0);
    await page.locator('.ihead__says a').click();
    await expect(page).toHaveURL(new RegExp(`${OFFICIAL_ONLY[0]}$`));
  });

  test('an issue page with figures too old to draw lists every one, with the table open', async ({ page }) => {
    test.skip(!TOO_OLD_PAGES.length, TOO_OLD_WHY);
    await page.goto(TOO_OLD_PAGES.includes('/gaziantep/safety/') ? '/gaziantep/safety/' : TOO_OLD_PAGES[0], { waitUntil: 'networkidle' });
    await expect(page.locator('#chart-h')).toHaveText('Every figure collected');
    await expect(page.locator('.chart')).toHaveCount(0);
    await expect(page.locator('.ihead__line')).toHaveCount(0);
    const table = page.locator('main table').first();
    await expect(table).toBeVisible();
    await expect(table.locator('thead th').first()).toHaveText('Year');
    expect(await table.locator('tbody tr').count()).toBeGreaterThanOrEqual(1);
    expect(await table.locator('tbody [data-trace]').count()).toBeGreaterThanOrEqual(1);
  });

  // Found by running the accessibility checker over every page (the audit's second run, 2026-12-10):
  // a table taller than its box scrolls inside it, and Safari gives a box that scrolls no focus by
  // itself. On the 57 issue pages that open on such a table, the rows below the box's edge could
  // not be reached without a pointer.
  // In preview the page is Berlin's environment, which opens on its table. Once the gates are
  // frozen no page opens on a table (its figures would be too old to pass), so the same box is
  // opened on a drawn page with a long monthly table: the box and its keyboard reach are the same.
  test('a table taller than its box is reached and moved with the keyboard', async ({ page }) => {
    const opensOnTable = TOO_OLD_PAGES.includes('/berlin/environment/');
    await page.goto(opensOnTable ? '/berlin/environment/' : '/new-york/safety/', { waitUntil: 'networkidle' });
    if (!opensOnTable) await page.locator('details.table summary').first().click();
    const box = page.getByRole('region', { name: 'The numbers as a table' });
    await expect(box).toBeVisible();
    expect(await box.evaluate((el) => el.scrollHeight - el.clientHeight)).toBeGreaterThan(40);
    await expect(box).toHaveAttribute('tabindex', '0');
    await box.focus();
    expect(await box.evaluate((el) => document.activeElement === el)).toBe(true);
    // The key is held as long as a finger holds one. Safari's engine on a Mac moves a box for as long
    // as an arrow key is down, so a press of no length at all moves nothing there, not even the page.
    await page.keyboard.press('ArrowDown', { delay: 150 });
    await expect.poll(() => box.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
  });
});

for (const path of CITY_PAGES) {
  test.describe(`${path} playhead`, () => {
    test('keyboard: a stave is reached with Tab and read month by month', async ({ page }) => {
      await page.goto(path);
      const plot = page.locator('.score--open [data-stave] .stave__plot').first();
      for (let i = 0; i < 60; i++) {
        await page.keyboard.press('Tab');
        if (await plot.evaluate((el) => el === document.activeElement)) break;
      }
      await expect(plot).toBeFocused();
      const chip = page.locator('.score--open [data-chip]');
      await page.keyboard.press('Home');
      await expect(chip).toHaveText('Jan 2015');
      await page.keyboard.press('ArrowRight');
      await expect(chip).toHaveText('Feb 2015');
      await page.keyboard.press('Shift+ArrowRight');
      await expect(chip).toHaveText('Feb 2016');
      await page.keyboard.press('ArrowLeft');
      await expect(chip).toHaveText('Jan 2016');
      // The values are said for the stave whose keys were pressed.
      const name = await plot.evaluate((el) => el.closest('.stave')!.querySelector('.stave__name')!.textContent!.trim());
      await expect(page.locator('.score--open [aria-live="polite"]')).toHaveText(new RegExp(`^${name}, January 2016\\.`));
      await page.keyboard.press('Escape');
      await expect(chip).toBeHidden();
    });

    test('the playhead at the latest month reads the same figures as the sentences', async ({ page }) => {
      test.skip(!WITH_ATTENTION.includes(path), 'no news or search line on this page');
      await page.goto(path);
      const staves = page.locator('.score--open [data-stave]');
      const count = await staves.count();
      await staves.first().locator('.stave__plot').focus();
      await page.keyboard.press('End');
      await expect(page.locator('.score--open [data-then]:not([hidden])').first()).toBeVisible();
      let checked = 0;
      for (let i = 0; i < count; i++) {
        const stave = staves.nth(i);
        for (const voice of ['news', 'search']) {
          const said = stave.locator(`[data-now] .att--${voice} data`).first();
          if ((await said.count()) === 0) continue;
          const figure = (await said.textContent())!.trim();
          await expect(stave.locator(`[data-then] .att--${voice}`)).toContainText(figure);
          checked++;
        }
      }
      expect(checked).toBeGreaterThan(0);
    });

    test("a stave's title is a link that can be hit along its whole length", async ({ page }) => {
      await page.goto(path);
      const link = page.locator('.score--open .stave__title a').nth(1);
      await link.scrollIntoViewIfNeeded();
      await page.waitForTimeout(700);
      const hits = await link.evaluate((a) => {
        const r = a.getBoundingClientRect();
        let on = 0;
        for (let i = 0; i < 15; i++) {
          const el = document.elementFromPoint(r.left + ((i + 0.5) / 15) * r.width, r.top + r.height / 2);
          if (el && a.contains(el)) on++;
        }
        return on;
      });
      expect(hits).toBe(15);
    });
  });
}

// ---------------------------------------------------------------------------------------------
// Issue pages

for (const path of ISSUE_PAGES) {
  test.describe(`${path} issue`, () => {
    test('no WebGL and no canvas', async ({ page }) => {
      await watchCanvas(page);
      await page.goto(path, { waitUntil: 'networkidle' });
      expect(await page.locator('canvas').count()).toBe(0);
      expect((await probe(page)).contexts).toEqual([]);
    });

    test('no card: each reading turns over to say how we know, and turns back', async ({ page }) => {
      await page.goto(path, { waitUntil: 'networkidle' });
      await expect(page.locator('[data-flip], .flip, .card')).toHaveCount(0);
      const turn = page.locator('[data-turn]').first();
      const [go, back] = [turn.locator('[data-turn-front] [data-turn-go]'), turn.locator('[data-turn-back] [data-turn-go]')];
      await expect(go).toBeVisible();
      // Nothing about the turn draws a box.
      const boxed = await turn.evaluate((el) => [el, ...el.querySelectorAll('.turn__face')].some((n) => { const cs = getComputedStyle(n); return cs.boxShadow !== 'none' || parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderRadius) > 0 || cs.backgroundColor !== 'rgba(0, 0, 0, 0)'; }));
      expect(boxed).toBe(false);
      await go.focus();
      await page.keyboard.press('Enter');
      await expect(turn).toHaveClass(/is-turned/);
      await expect(go).toHaveAttribute('aria-expanded', 'true');
      await expect(back).toBeFocused();
      // The side turned away cannot be reached.
      expect(await turn.locator('[data-turn-front]').evaluate((el) => (el as HTMLElement).inert)).toBe(true);
      await page.keyboard.press('Enter');
      await expect(turn).not.toHaveClass(/is-turned/);
      await expect(go).toBeFocused();
    });

    test('turning the head\u2019s reading moves neither the page nor the line, and its back is short', async ({ page }) => {
      await page.goto(path, { waitUntil: 'networkidle' });
      await page.waitForTimeout(500);
      const measure = () =>
        page.evaluate(() => {
          const line = document.querySelector('.ihead__line svg')!.getBoundingClientRect();
          const back = document.querySelector('.ihead [data-turn-back]')!;
          return { y: scrollY, head: document.querySelector<HTMLElement>('.ihead')!.offsetHeight, line: [line.top, line.height].map(Math.round), backBottom: back.getBoundingClientRect().bottom, vh: innerHeight, words: (back.textContent ?? '').trim().split(/\s+/).length, paras: back.querySelectorAll('p').length };
        });
      const before = await measure();
      await page.locator('.ihead [data-turn-front] [data-turn-go]').click();
      await expect(page.locator('.ihead [data-turn]')).toHaveClass(/is-turned/);
      await page.waitForTimeout(1300);
      const after = await measure();
      expect(after.y).toBe(before.y);
      expect(after.head).toBe(before.head);
      expect(after.line).toEqual(before.line);
      expect(after.backBottom).toBeLessThanOrEqual(after.vh);
      // Two short paragraphs at most and the way on to Sources. The long form lives there.
      expect(after.paras).toBeLessThanOrEqual(3);
      expect(after.words).toBeLessThan(90);
      expect(await text(page, '.ihead [data-turn-back]')).not.toMatch(/[a-z0-9]+_[a-z0-9_]+/);
      const more = page.locator('.ihead [data-turn-back] .how__more a');
      await expect(more).toHaveAttribute('href', '#built');
      await more.click();
      await expect(page.locator('#built')).toBeInViewport();
      // A source's own name for a column or a table is set as a reference, not as prose.
      const loose = await page.locator('#built').evaluate((el) => {
        const clone = el.cloneNode(true) as HTMLElement;
        clone.querySelectorAll('code').forEach((c) => c.remove());
        return (clone.textContent ?? '').match(/\b[a-z0-9]+(?:_[a-z0-9]+)+\b/g) ?? [];
      });
      expect(loose).toEqual([]);
    });

    test('the way back does not sit on the wordmark', async ({ page }) => {
      await page.goto(path);
      const boxes = await page.evaluate(() => {
        const box = (s: string) => document.querySelector(s)!.getBoundingClientRect();
        const a = box('.crumbs');
        const b = box('.mast a');
        return { a: [a.left, a.top, a.right, a.bottom], b: [b.left, b.top, b.right, b.bottom] };
      });
      const apart = boxes.a[0] >= boxes.b[2] || boxes.a[2] <= boxes.b[0] || boxes.a[1] >= boxes.b[3] || boxes.a[3] <= boxes.b[1];
      expect(apart).toBe(true);
    });

    test('chart lines and section rules draw as far as the page has scrolled', async ({ page }) => {
      await page.goto(path, { waitUntil: 'networkidle' });
      const plot = page.locator('.chart__plot[data-reveal]');
      await expect(plot).not.toHaveClass(/is-in/);
      await plot.evaluate((el) => window.scrollTo(0, window.scrollY + el.getBoundingClientRect().top - window.innerHeight * 0.3));
      await expect(plot).toHaveClass(/is-in/);
    });

    test('keyboard: the chart is read month by month', async ({ page }) => {
      await page.goto(path);
      const chart = page.locator('[data-stave]').first();
      await chart.focus();
      await page.keyboard.press('Home');
      await expect(chart).toHaveAttribute('data-loaded', '');
      const readout = chart.locator('[role="status"]');
      await expect(readout).toBeVisible();
      await expect(readout).toContainText('Jan 2015');
      await page.keyboard.press('ArrowRight');
      await expect(readout).toContainText('Feb 2015');
      await page.keyboard.press('Escape');
      await expect(readout).toBeHidden();
    });

    test('the table holds the figures behind the chart', async ({ page }) => {
      await page.goto(path);
      await page.locator('details summary', { hasText: 'table' }).click();
      const table = page.locator('details table');
      await expect(table).toBeVisible();
      expect(await table.locator('tbody tr').count()).toBeGreaterThan(100);
      expect(await table.locator('thead th[scope="col"]').count()).toBeGreaterThan(1);
    });

    test('each gap reads as one plain sentence, and a part\u2019s note never sits in its column on a wide page', async ({ page }) => {
      await page.goto(path);
      const rows = page.locator('.gaps__item');
      if ((await rows.count()) === 0) test.skip();
      // What a screen reader is given, whatever the columns show.
      for (const text of await rows.evaluateAll((els) => els.map((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim()))) {
        expect(text).toMatch(/^[A-Z][a-z]+ \d{4} to [A-Z][a-z]+ \d{4} ?: the official figure was getting (better|worse) while (news coverage|search interest) was (rising|falling) ?\.$/);
      }
      const { wide, clear } = await page.evaluate(() => {
        const wide = matchMedia('(min-width: 56.01rem)').matches;
        const clear = [...document.querySelectorAll('.block__note')].every((note) => {
          const matter = [...note.parentElement!.children].find((el) => el !== note && el.tagName !== 'H2')!;
          const [n, m] = [note.getBoundingClientRect(), matter.getBoundingClientRect()];
          return wide ? n.right <= m.left : n.bottom <= m.top;
        });
        return { wide, clear };
      });
      expect(clear, wide ? 'a note stands in the margin, left of what it describes' : 'a note comes before what it describes').toBe(true);
    });
  });
}

// ---------------------------------------------------------------------------------------------
// The front door: Earth at night

test.describe('/ the globe', () => {
  // The Earth's own turn is held here: these are about the page as it opens and at rest. With the
  // turn running, every one of them is the business of tests/turn.spec.ts.
  test.beforeEach(async ({ page }) => {
    await holdEarth(page);
  });

  test('WebGL starts after first paint', async ({ page }) => {
    await watchCanvas(page);
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('h1')).toBeVisible();
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    const { painted, glAt } = await probe(page);
    if (glAt) expect(glAt).toBeGreaterThanOrEqual(painted);
  });

  test('search is in the headline, ready at once, and opens a city', async ({ page }) => {
    await page.goto('/');
    const input = page.locator('#earth-find');
    await expect(input).toBeVisible({ timeout: 1500 });
    await input.fill('lond');
    const first = page.locator('#earth-hits [role="option"]').first();
    await expect(first).toContainText('London', { timeout: 15000 });
    await page.keyboard.press('Enter');
    await page.waitForURL('**/london/', { timeout: 15000 });
    await expect(page.locator('h1')).toHaveText(/London/);
  });

  test('a name typed before the places have arrived is still found, and nothing heavy goes ahead of the list', async ({ page }) => {
    // Count what the globe draws and the pictures it puts up.
    await page.addInitScript(() => {
      const count = { draws: 0, pictures: 0 };
      (window as unknown as { ochHeavy: typeof count }).ochHeavy = count;
      for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
        if (!C) continue;
        const draw = C.prototype.drawArrays;
        C.prototype.drawArrays = function (...a) {
          count.draws++;
          return draw.apply(this, a);
        };
        const put = C.prototype.texImage2D as (...a: unknown[]) => void;
        (C.prototype as unknown as { texImage2D: typeof put }).texImage2D = function (this: unknown, ...a: unknown[]) {
          // The form that takes a picture has six parts. The others set up empty textures.
          if (a.length === 6) count.pictures++;
          return put.apply(this, a);
        };
      }
    });
    const heavy = (): Promise<{ draws: number; pictures: number }> => page.evaluate(() => ({ ...(window as unknown as { ochHeavy: { draws: number; pictures: number } }).ochHeavy }));
    // Hold the list of places back, type, then let it through.
    let release: () => void = () => {};
    const held = new Promise<void>((r) => (release = r));
    await page.route('**/globe/lights.json', async (route) => {
      await held;
      await route.continue();
    });
    const picture = page.waitForResponse('**/globe/night-*.webp', { timeout: 30000 });
    await page.goto('/');
    const input = page.locator('#earth-find');
    await input.fill('london');
    // The Earth's picture has arrived by now, and the list has not.
    await (await picture).finished();
    await page.waitForTimeout(1500);
    await expect(page.locator('#earth-hits [role="option"]')).toHaveCount(0);
    expect(await heavy(), 'drawn or put up before the place list was in').toEqual({ draws: 0, pictures: 0 });
    release();
    await expect(page.locator('#earth-hits [role="option"]').first()).toContainText('London', { timeout: 15000 });
    // Then the globe goes on as it always did.
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    const after = await heavy();
    expect(after.pictures, 'the picture was put up').toBeGreaterThan(0);
    expect(after.draws, 'the globe was drawn').toBeGreaterThan(0);
  });

  test('search answers for a place with no page', async ({ page }) => {
    await page.goto('/');
    const input = page.locator('#earth-find');
    await input.fill('shenzhen');
    const first = page.locator('#earth-hits [role="option"]').first();
    // The first answer on a page just opened waits for the page's script to start, which a busy
    // machine can hold back for seconds. This test is about what the answer says.
    await expect(first).toContainText('Shenzhen', { timeout: 15000 });
    await expect(first).toContainText('No page yet. Nearest with one: Hong Kong');
    // Far from every page, it says so and offers nothing it does not have.
    await input.fill('lagos');
    await expect(first).toContainText('Lagos');
    await expect(first).toContainText('No page yet, and none nearby');
  });

  // Break pass of the phone revision: letters NFD leaves whole (ł, ı) are found by the plain letters
  // people type for them, as in the footer's find field.
  test('search finds a name typed in plain letters', async ({ page }) => {
    await page.goto('/');
    const input = page.locator('#earth-find');
    const first = page.locator('#earth-hits [role="option"]').first();
    for (const [typed, name] of [['lodz', 'Łódź'], ['wroclaw', 'Wrocław'], ['diyarbakir', 'Diyarbakır']] as const) {
      await input.fill(typed);
      await expect(first).toContainText(name, { timeout: 15000 });
    }
  });

  test('keyboard: the arrow keys step from city to city, the lines never let go, and Enter opens the tied city', async ({ page }) => {
    // Nothing here is timed, and five steps and a city's page take one of GitHub's slowest machines
    // more than the usual half minute: one ran out of it waiting for the page Enter had opened.
    test.setTimeout(120000);
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    const globe = page.locator('.earth__globe');
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 10000 });
    await globe.focus();
    const seen = [await tag.getAttribute('href')];
    for (let i = 0; i < 5; i++) {
      await page.keyboard.press('ArrowRight');
      // Each press moves the lines to another city with a page, and they are tied again when the turn ends.
      await expect.poll(async () => ((await tag.getAttribute('class')) ?? '').includes('is-on') && (await tag.getAttribute('href')) !== seen[seen.length - 1], { timeout: 15000 }).toBe(true);
      const href = await tag.getAttribute('href');
      expect(href).toMatch(/^\/[a-z-]+\/$/);
      seen.push(href);
      await expect(page.locator('[data-earth]')).not.toHaveClass(/is-empty/);
    }
    const href = seen[seen.length - 1]!;
    await page.keyboard.press('Enter');
    await page.waitForURL(`**${href}`, { timeout: 15000 });
  });

  test('turned to a view with no page, it says so and offers the nearest city', async ({ page }) => {
    // The page starts on the South Pacific, as a visitor's turn would leave it: no city with a
    // page is in view. Set directly, so the test does not turn the Earth by hand and wait on time.
    await page.addInitScript(() => {
      (window as unknown as { ochView: { lat: number; lon: number } }).ochView = { lat: -58, lon: -130 };
    });
    await page.goto('/', { waitUntil: 'networkidle' });
    const earth = page.locator('[data-earth]');
    await expect(earth).toHaveClass(/is-live/, { timeout: 30000 });
    await expect(earth).toHaveClass(/is-empty/, { timeout: 15000 });
    const none = page.locator('.earth__hint-none');
    await expect(none).toBeVisible();
    await expect(none).toContainText('No city with a page in this view yet');
    const nearest = page.locator('[data-earth-nearest]');
    const name = (await nearest.textContent())?.trim() ?? '';
    expect(name.length).toBeGreaterThan(1);
    await nearest.click();
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await expect(earth).not.toHaveClass(/is-empty/);
    await expect(page.locator('[data-earth-tag-name]')).toHaveText(name);
  });

  test('on a phone a finger that moves up the Earth scrolls the page and leaves the Earth as it was, and a finger that moves sideways turns it', async ({ page, browserName }, info) => {
    test.skip(info.project.name !== 'phone', 'a finger is a phone\u2019s');
    // The touches are real ones, sent through Chromium's own protocol: Playwright's tap and mouse never scroll a page.
    test.skip(browserName !== 'chromium', 'real touches are sent through Chromium\u2019s protocol');
    // Each touch waits for the page to take it, and a machine that draws the Earth in software
    // (CI's has no graphics card) takes a frame or more over each one while the Earth turns.
    test.slow();
    await page.goto('/', { waitUntil: 'networkidle' });
    const earth = page.locator('[data-earth]');
    await expect(earth).toHaveClass(/is-live/, { timeout: 30000 });
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    const cdp = await page.context().newCDPSession(page);
    const { width, height } = page.viewportSize()!;
    const finger = async (fx: number, fy: number, dx: number, dy: number): Promise<void> => {
      const [x, y] = [Math.round(width * fx), Math.round(height * fy)];
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      for (let i = 1; i <= 14; i++) {
        await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + Math.round((width * dx * i) / 14), y: y + Math.round((height * dy * i) / 14) }] });
        await page.waitForTimeout(16);
      }
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    };
    // Up, from the middle of the picture and from low on it, where the headline lies over the Earth.
    // The picture fills the first screen, so if these do not scroll, nothing below it can be reached.
    for (const fy of [0.4, 0.8]) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await finger(0.5, fy, 0, -0.4);
      await expect.poll(() => page.evaluate(() => window.scrollY), { message: `a swipe up from ${fy} of the way down scrolls the page` }).toBeGreaterThan(height * 0.2);
    }
    // The scroll was not taken for a turn or a tap: the Earth, its label and the page are as they were.
    expect(new URL(page.url()).pathname).toBe('/');
    await expect(earth).not.toHaveClass(/is-used/);
    await expect(tag).toHaveClass(/is-on/);
    // Sideways, the page stays where it is and the Earth turns.
    await page.evaluate(() => window.scrollTo(0, 0));
    await finger(0.75, 0.4, -0.5, 0);
    await expect(earth).toHaveClass(/is-used/);
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
  });

  // The page opens on a city by the visitor's clock (Hong Kong from UTC, where CI runs; New York
  // from an American time zone). New York is the hard case: Philadelphia's and Boston's lights lie
  // under its ring on a phone, and a tap where the three lines end used to open Philadelphia.
  for (const zone of ['UTC', 'America/New_York']) {
    test.describe(`with the clock set to ${zone}`, () => {
      test.use({ timezoneId: zone });
      test('a press where the three lines end opens the city the label names: a tap on a phone, a click with a mouse', async ({ page }, info) => {
        await page.goto('/', { waitUntil: 'networkidle' });
        await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
        const tag = page.locator('[data-earth-tag]');
        await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
        const href = (await tag.getAttribute('href')) ?? '';
        expect(href).toBe(zone === 'UTC' ? '/hong-kong/' : '/new-york/');
        // The lines end at the edge of the city's ring. They come to it like a spring, so their
        // end is read once it has stopped moving: on a slow machine the label is on before that.
        const end = (): Promise<number[]> => page.evaluate(() => (document.querySelector('[data-tie="news"]')?.getAttribute('d') ?? '').trim().split(/[ C]/).slice(-2).map(Number));
        let [x, y] = await end();
        await expect
          .poll(
            async () => {
              const [wasX, wasY] = [x, y];
              await page.waitForTimeout(300);
              [x, y] = await end();
              return Math.hypot(x - wasX, y - wasY);
            },
            { message: 'how far the end of the lines moved in the last third of a second', timeout: 15000 },
          )
          .toBeLessThan(0.5);
        expect(x).toBeGreaterThan(0);
        expect(y).toBeGreaterThan(0);
        if (info.project.name === 'phone') await page.touchscreen.tap(x, y);
        else await page.mouse.click(x, y);
        await page.waitForURL(`**${href}`, { timeout: 15000 });
      });
    });
  }

  test('with WebGL off the still stays and search still works', async ({ page }) => {
    await watchCanvas(page, { noWebGL: true });
    const stills: string[] = [];
    page.on('request', (r) => /\/globe\/still-/.test(r.url()) && stills.push(r.url()));
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('.earth img').first()).toBeVisible();
    expect(stills.length).toBe(1);
    expect(await page.locator('.earth__still img').evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth)).toBeGreaterThan(0);
    // The still keeps the signature: the three lines run to one city, and its label opens that city's page.
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toBeVisible({ timeout: 15000 });
    await expect(tag).toHaveAttribute('href', '/hong-kong/');
    const still = await page.evaluate(() => {
      const ends = [...document.querySelectorAll('[data-tie]')].map((p) => (p.getAttribute('d') ?? '').trim().split(/[ C]/).slice(-2).map(Number));
      const t = document.querySelector('[data-earth-tag]')!.getBoundingClientRect();
      const words = document.querySelector('.earth__key')!.getBoundingClientRect();
      return { ends, tag: [t.left, t.top, t.right, t.bottom], words: [words.left, words.top, words.right, words.bottom], w: innerWidth, h: innerHeight };
    });
    expect(still.ends.length).toBe(3);
    for (const e of still.ends) {
      expect(Math.abs(e[0] - still.ends[1][0])).toBeLessThan(24);
      expect(Math.abs(e[1] - still.ends[1][1])).toBeLessThan(24);
      expect(e[0]).toBeGreaterThan(0);
      expect(e[0]).toBeLessThan(still.w);
      expect(e[1]).toBeGreaterThan(60);
      expect(e[1]).toBeLessThan(still.words[1]);
    }
    // The label is inside the window and clear of the headline.
    expect(still.tag[0]).toBeGreaterThanOrEqual(0);
    expect(still.tag[2]).toBeLessThanOrEqual(still.w);
    expect(still.tag[3] <= still.words[1] || still.tag[0] >= still.words[2]).toBe(true);
    await page.locator('#earth-find').fill('hong');
    await expect(page.locator('#earth-hits [role="option"]').first()).toContainText('Hong Kong', { timeout: 15000 });
    await page.keyboard.press('Enter');
    await page.waitForURL('**/hong-kong/', { timeout: 15000 });
  });

  test('the still picture is fetched only where it is shown: never while the canvas runs, always without script', async ({ page, browser, baseURL }) => {
    const stills: string[] = [];
    page.on('request', (r) => /\/globe\/still-/.test(r.url()) && stills.push(r.url()));
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    expect(stills).toEqual([]);
    await expect(page.locator('.earth__still')).toHaveCount(0);
    // With no script the picture is in the page from the start.
    const context = await browser.newContext({ javaScriptEnabled: false });
    const plain = await context.newPage();
    await plain.goto(baseURL + '/', { waitUntil: 'load' });
    const img = plain.locator('.earth__still img');
    await expect(img).toBeVisible();
    expect(await img.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth)).toBeGreaterThan(0);
    await context.close();
  });

  test('the drop\u2019s note for a light with no page keeps clear of the three lines and the label', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the drop is for a mouse');
    test.setTimeout(90000);
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 10000 });
    // Where the lines end, as the page draws them: the city they run to.
    const [cx, cy] = await page.locator('[data-tie="official"]').evaluate((p: SVGPathElement) => {
      const q = p.getPointAtLength(p.getTotalLength()).matrixTransform(p.getScreenCTM()!);
      return [q.x, q.y];
    });
    const { width, height } = page.viewportSize()!;
    let shown = 0;
    // The drop is walked over the ground the lines cross, on both sides of them.
    for (let y = cy - 40; y <= Math.min(cy + 310, height - 40); y += 70) {
      for (let x = Math.max(60, cx - 420); x <= Math.min(cx + 180, width - 40); x += 60) {
        await page.mouse.move(x, y, { steps: 2 });
        await page.waitForTimeout(220);
        const hit = await page.evaluate(() => {
          const note = document.querySelector<HTMLElement>('[data-earth-note]')!;
          if (!note.classList.contains('is-on')) return undefined;
          const b = note.getBoundingClientRect();
          const inside = (x: number, y: number) => x > b.left - 4 && x < b.right + 4 && y > b.top - 2 && y < b.bottom + 2;
          for (const p of document.querySelectorAll<SVGPathElement>('[data-tie]')) {
            const n = p.getTotalLength();
            const m = p.getScreenCTM()!;
            for (let d = 0; d <= n; d += 3) {
              const q = p.getPointAtLength(d).matrixTransform(m);
              if (inside(q.x, q.y)) return `"${note.textContent}" lies on a line`;
            }
          }
          const t = document.querySelector('[data-earth-tag]')!.getBoundingClientRect();
          if (b.left < t.right && b.right > t.left && b.top < t.bottom && b.bottom > t.top) return `"${note.textContent}" lies on the label`;
          return '';
        });
        if (hit === undefined) continue;
        shown++;
        expect(hit, `with the pointer at ${Math.round(x)}, ${Math.round(y)}`).toBe('');
      }
    }
    // The walk means something only if the note came up along the way.
    expect(shown).toBeGreaterThan(5);
  });

  test('at rest nothing on the first screen moves', async ({ page }) => {
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    await page.waitForTimeout(4000);
    const running = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').length);
    expect(running).toBe(0);
  });

  test('at rest the page asks for no frames and draws nothing, and the pointer wakes it', async ({ page }) => {
    // This counts frames and draws; it does not time them. Its waits add up to about half the
    // usual thirty seconds on a fast machine, and on CI's runner, which draws the Earth in
    // software, the phone shape ran past thirty now and then. Three times the usual time.
    test.slow();
    await page.addInitScript(() => {
      const count = { frames: 0, draws: 0 };
      (window as unknown as { ochCount: typeof count }).ochCount = count;
      const raf = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = (cb) =>
        raf((t) => {
          count.frames++;
          cb(t);
        });
      for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
        if (!C) continue;
        const draw = C.prototype.drawArrays;
        C.prototype.drawArrays = function (...a) {
          count.draws++;
          return draw.apply(this, a);
        };
      }
    });
    const read = (): Promise<{ frames: number; draws: number }> => page.evaluate(() => ({ ...(window as unknown as { ochCount: { frames: number; draws: number } }).ochCount }));
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    // The lights take a second and a half to come on, and the loop stops most of a second after
    // the picture last changed. A slow machine takes longer to get there, so wait for it.
    let before = await read();
    await expect
      .poll(
        async () => {
          const earlier = before;
          await page.waitForTimeout(1000);
          before = await read();
          return before.frames - earlier.frames;
        },
        { message: 'frames asked for in a second, once the lights are on', timeout: 30000 },
      )
      .toBeLessThanOrEqual(1);
    expect(before.draws, 'the globe was drawn').toBeGreaterThan(0);
    await page.waitForTimeout(1500);
    const rest = await read();
    expect(rest.frames - before.frames, 'frames asked for at rest').toBeLessThanOrEqual(1);
    expect(rest.draws - before.draws, 'draws at rest').toBe(0);
    // Moving the pointer over the Earth starts it again.
    const box = (await page.locator('[data-earth]').boundingBox())!;
    await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.3);
    await page.mouse.move(box.x + box.width * 0.62, box.y + box.height * 0.34, { steps: 6 });
    await page.waitForTimeout(400);
    const woken = await read();
    expect(woken.frames - rest.frames, 'frames after the pointer moved').toBeGreaterThan(3);
  });

  // A phone takes back the graphics memory of a page left in the background and returns it empty:
  // every program, buffer and texture is gone. The Earth has to be made and drawn again. Before
  // this check it stayed black until the page was loaded again (the audit of 2026-12-09).
  test('the Earth is drawn again after the browser takes its graphics memory away and gives it back', async ({ page }) => {
    await page.addInitScript(() => {
      // After each draw to the screen: the share of the picture that is lit. The most seen is kept.
      // A share and not a count: a machine that cannot hold the frame rate is given a smaller picture
      // (quality in front.ts), and a count falls with it. On a machine that draws in software the
      // picture had shrunk twice before the context was taken, and the count that came back was
      // 37% of the first one with every light in place (the audit's second run, 2026-12-10).
      const lit = { most: 0, px: new Uint8Array(0) };
      (window as unknown as { ochLit: typeof lit }).ochLit = lit;
      for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
        if (!C) continue;
        const draw = C.prototype.drawArrays;
        C.prototype.drawArrays = function (...a) {
          draw.apply(this, a);
          if (this.getParameter(this.FRAMEBUFFER_BINDING)) return;
          const size = this.drawingBufferWidth * this.drawingBufferHeight * 4;
          if (lit.px.length !== size) lit.px = new Uint8Array(size);
          this.readPixels(0, 0, this.drawingBufferWidth, this.drawingBufferHeight, this.RGBA, this.UNSIGNED_BYTE, lit.px);
          let n = 0;
          for (let i = 0; i < size; i += 16) if (lit.px[i] > 90 || lit.px[i + 1] > 90 || lit.px[i + 2] > 90) n++;
          lit.most = Math.max(lit.most, n / (size / 16));
        };
      }
    });
    const most = (): Promise<number> => page.evaluate(() => (window as unknown as { ochLit: { most: number } }).ochLit.most);
    await page.goto('/');
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    await page.waitForTimeout(3000);
    const before = await most();
    expect(before, 'lit share of the picture as the page opens').toBeGreaterThan(0.005);
    const lost = await page.evaluate(async () => {
      const gl = document.querySelector<HTMLCanvasElement>('[data-earth-canvas]')!.getContext('webgl')!;
      const ext = gl.getExtension('WEBGL_lose_context');
      if (!ext) return null;
      ext.loseContext();
      await new Promise((done) => setTimeout(done, 400));
      const away = gl.isContextLost();
      (window as unknown as { ochLit: { most: number } }).ochLit.most = 0;
      ext.restoreContext();
      return away;
    });
    test.skip(lost === null, 'this browser cannot be asked to give up a context');
    expect(lost, 'the context was taken away').toBe(true);
    await expect.poll(most, { message: 'lit share of the picture once the context is back', timeout: 20000 }).toBeGreaterThan(before * 0.6);
  });
});

// ---------------------------------------------------------------------------------------------
// The first screen holds at most five blocks of text (Cayden, 2026-12-07). Counted the way the
// reviewer counts: text is grouped by its nearest block, blocks in one list or nav are one, and
// a control set as the last words of a sentence belongs to that sentence.

const firstScreen = (page: Page): Promise<string[]> =>
  page.evaluate(() => {
    const BLOCK = 'h1,h2,h3,h4,h5,h6,p,li,dt,dd,figcaption,label,button,a,summary,th,td,blockquote,legend,caption,input,output';
    const LIST = 'nav,ul,ol,menu,dl,[role=list],[role=tablist],[role=listbox],[role=menu],[role=toolbar]';
    const seen = new Set<Element>();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const visible = (el: Element): boolean => {
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.05) return false;
      const r = el.getBoundingClientRect();
      return r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
    };
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const el = n.parentElement;
      if (!el || !(n.textContent ?? '').trim() || el.closest('script,style,noscript,template,.visually-hidden,.skip')) continue;
      if (!visible(el)) continue;
      // A chart's own labels are hidden from a screen reader, but they are on the screen: the whole
      // chart counts as one thing, as the reviewer counts it.
      // A chart drawn as a figure is one thing with everything in it.
      const fig = el.closest('figure');
      if (fig) {
        seen.add(fig);
        continue;
      }
      const hidden = el.closest('[aria-hidden="true"]');
      if (hidden) {
        // Hidden text inside a block or a list (a separator, a mark) belongs to it.
        const owner = hidden.parentElement?.closest(LIST) ?? hidden.parentElement?.closest(BLOCK);
        let top = hidden;
        for (let up = top.parentElement?.closest('[aria-hidden="true"]'); up; up = up.parentElement?.closest('[aria-hidden="true"]')) top = up;
        seen.add(owner ?? top);
        continue;
      }
      let block: Element = el.closest(BLOCK) ?? el;
      // A control that ends a sentence, or a field that ends a headline, is part of it.
      const inside = block.matches('button,a,input,label') ? block.parentElement?.closest('p,h1,h2,h3') : null;
      if (inside) block = inside;
      // The front door's headline and the search field it ends in are one form.
      seen.add(block.closest('form[role=search]') ?? block.closest(LIST) ?? block);
    }
    const input = document.querySelector('input:not([type=hidden])');
    if (input && visible(input)) seen.add(input.closest('form[role=search]') ?? input.closest('p,h1,h2,h3') ?? input);
    return [...seen].map((el) => `${el.tagName.toLowerCase()}.${(el.getAttribute('class') ?? '').split(' ')[0]}`);
  });

// A pointer left lying on the Earth is not a choice. With the mouse resting on a region thick with
// pages, each arrow key still takes the lines to the city it stepped to, which the Earth turns to the
// middle of the picture, and not to whichever city the turn brought under the resting drop.
test.describe('/ arrow keys with the pointer at rest', () => {
  test.use({ timezoneId: 'America/Chicago' });
  test('a city stepped to keeps the lines until the pointer next moves', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await holdEarth(page);
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 10000 });
    const { width, height } = page.viewportSize()!;
    // The drop opens and comes to rest on the lit side, a little way from the middle of the picture:
    // near enough that the turns bring cities with pages under it.
    const rest = [width * 0.45, height * 0.45];
    await page.mouse.move(rest[0] - 60, rest[1] + 40, { steps: 4 });
    await page.mouse.move(rest[0], rest[1], { steps: 4 });
    await page.waitForTimeout(600);
    await page.locator('.earth__globe').focus();
    const seen: string[] = [];
    for (const key of ['ArrowLeft', 'ArrowLeft', 'ArrowLeft', 'ArrowRight', 'ArrowRight', 'ArrowLeft']) {
      await page.keyboard.press(key);
      // The turn ends, and whatever would take the lines from the city asked for has had its chance.
      await page.waitForTimeout(4000);
      await expect(tag).toHaveClass(/is-on/);
      seen.push((await tag.getAttribute('href')) ?? '');
      const [x, y] = await page.locator('[data-tie="official"]').evaluate((p: SVGPathElement) => {
        const q = p.getPointAtLength(p.getTotalLength()).matrixTransform(p.getScreenCTM()!);
        return [q.x, q.y];
      });
      // The lines end at the city brought to the middle of the lit picture, not under the pointer.
      expect(Math.hypot(x - width * 0.6, y - height * 0.42), `after ${key} the lines run to ${seen[seen.length - 1]} at ${Math.round(x)}, ${Math.round(y)}`).toBeLessThan(60);
    }
    // Every press moved on to another city.
    for (let i = 1; i < seen.length; i++) expect(seen[i]).not.toBe(seen[i - 1]);
  });
});

// The window each project opens with, then the other sizes the design is reviewed at, a tablet
// held upright and a tall desktop among them.
const WINDOWS: ([number, number] | null)[] = [null, [1920, 1080], [1280, 720], [820, 1180], [1440, 1440]];

// The reviewer's sizes for the pages at scale add a short phone and the preview frame's shapes.
const MORE_WINDOWS: [number, number][] = [[390, 660], [1100, 600], [1440, 700]];
for (const path of ['/', '/new-york/', ...OFFICIAL_ONLY, ...(NO_LINE ? [NO_LINE] : []), '/new-york/housing/', ...NEWS_ONLY_PAGES, ...QUESTION_PAGES, ...RANKING_PAGES, ...SITE_PAGES]) {
  const extra = PAGES.slice(0, DOORS.length + CITY_PAGES.length + OFFICIAL_ONLY.length).includes(path) || path === NO_LINE || path === '/new-york/housing/' ? [] : MORE_WINDOWS;
  for (const size of [...WINDOWS, ...extra]) {
    const at = size ? ` at ${size[0]} by ${size[1]}` : '';
    test(`${path} first screen${at}: five blocks of text or fewer`, async ({ page }, info) => {
      test.skip(size !== null && info.project.name !== 'desktop', 'the other sizes run once, from the desktop project');
      if (size) await page.setViewportSize({ width: size[0], height: size[1] });
      await page.goto(path, { waitUntil: 'networkidle' });
      await page.waitForTimeout(path === '/' ? 4500 : 1500);
      const blocks = await firstScreen(page);
      expect(blocks.length, blocks.join(' | ')).toBeLessThanOrEqual(5);
    });
  }
}

// An issue page whose official series could not be collected, and that draws no voice, is the plain
// page every other page with nothing shown is: the issue's name, one paragraph that says why each
// voice is not shown, one link, and the first screen to itself. /london/health/ kept the full head,
// "Attention" and two label-and-sentence pairs: seven blocks on a phone (design rescore for launch,
// 2026-12-13). The pages are read from the data: an official file whose series holds no figure.
const ISSUE_NAMES: Record<string, string> = Object.fromEntries(
  (JSON.parse(readFileSync(new URL('../../data/methods.json', import.meta.url), 'utf8')).issues as { id: string; name: string }[]).map((i) => [i.id, i.name]),
);
const UNCOLLECTED: { path: string; issue: string; attention: ('news' | 'search')[] }[] = CITIES.filter(listed).flatMap((c) =>
  Object.keys(ISSUE_NAMES)
    .filter((i) => {
      const f = officialFile(c.id, i);
      return !!f && !f.components.some((k) => k.values.length);
    })
    .map((i) => ({ path: `/${c.id}/${i}/`, issue: i, attention: (['news', 'search'] as const).filter((k) => c.voices[k].issues_with_data.includes(i)) })),
);
test.describe('an issue page whose official series could not be collected', () => {
  test('draws nothing, so it is the plain page: its name, one paragraph with every cause, one link', async ({ request }, info) => {
    test.skip(info.project.name !== 'desktop', 'the files are the same for every window');
    let checked = 0;
    for (const u of UNCOLLECTED) {
      const html = await (await request.get(u.path)).text();
      // A page that draws a voice has a line in its head and is not in this state.
      if (html.includes('data-ihead-line')) continue;
      checked++;
      const head = /<header class="([^"]*)"[^>]*data-ihead[^>]*>(.*?)<\/header>/s.exec(html)!;
      expect(head[1], u.path).toContain('ihead--bare');
      const says = /<div class="ihead__says"[^>]*>(.*?)<span id="opened"/s.exec(head[2])![1];
      const words = (t: string) => t.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
      expect(words(/<h1[^>]*>(.*?)<\/h1>/s.exec(head[2])![1]), u.path).toBe(ISSUE_NAMES[u.issue]);
      expect(says.match(/<p\b/g)?.length, u.path).toBe(1);
      expect(says.match(/<a\b/g)?.length, u.path).toBe(1);
      expect(says, u.path).not.toContain('data-turn-go');
      const text = words(says);
      expect(text, u.path).toMatch(/could not be collected/);
      if (u.attention.includes('news')) expect(text, u.path).toMatch(/\bnews\b/i);
      if (u.attention.includes('search')) expect(text, u.path).toMatch(/\bsearch/i);
      // A search hidden because its figures cover a wider area names that area, as the city's
      // other pages do ("cover England, which is wider than the city"): a named area can be checked.
      if (u.attention.includes('search')) {
        const s = JSON.parse(readFileSync(new URL(`../../data/search/${u.path.split('/')[1]}.json`, import.meta.url), 'utf8')) as { area?: { name: string }; gate: { checks: { id: string; passes: boolean }[] } };
        if (s.gate.checks.some((k) => k.id === 'area' && !k.passes)) expect(says.replace(/<\/?span[^>]*>/g, ''), u.path).toContain(`cover ${s.area!.name}, which is wider than the city`);
      }
      expect(html, u.path).not.toContain('id="att-h"');
      expect(html, u.path).not.toContain('id="src-h"');
    }
    test.skip(!checked, 'no page is in this state: every official series that could not be collected has a voice drawn beside it');
  });

  for (const [w, h] of [[390, 660], [320, 568]] as const) {
    test(`first screen at ${w} by ${h}: five blocks of text or fewer`, async ({ page }, info) => {
      test.skip(info.project.name !== 'desktop', 'the sizes are set here');
      const paths = UNCOLLECTED.map((u) => u.path);
      test.skip(!paths.length, 'every official series was collected');
      await page.setViewportSize({ width: w, height: h });
      for (const path of paths) {
        await page.goto(path, { waitUntil: 'networkidle' });
        await page.waitForTimeout(1500);
        const blocks = await firstScreen(page);
        expect(blocks.length, `${path}: ${blocks.join(' | ')}`).toBeLessThanOrEqual(5);
      }
    });
  }
});

// The opening view is chosen, not found: wherever the visitor is, the label names a city whose page
// has all three voices, it stands clear of the headline and inside the window, and the lines reach it.
for (const zone of ['Africa/Lagos', 'America/Sao_Paulo', 'Asia/Dubai', 'Australia/Sydney', 'Africa/Johannesburg']) {
  test.describe(`/ opening view from ${zone}`, () => {
    test.use({ timezoneId: zone });
    test('the label names a city with all three voices and stands clear', async ({ page }) => {
      await holdEarth(page);
      await page.goto('/', { waitUntil: 'networkidle' });
      await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
      const tag = page.locator('[data-earth-tag]');
      await expect(tag).toHaveClass(/is-on/, { timeout: 10000 });
      expect(['/new-york/', '/london/', '/hong-kong/']).toContain(await tag.getAttribute('href'));
      await page.waitForTimeout(2500);
      const seen = await page.evaluate(() => {
        const box = (el: Element | null): DOMRect => el!.getBoundingClientRect();
        const t = box(document.querySelector('[data-earth-tag]'));
        const lines = [...document.querySelectorAll('.earth__line, .earth__in--find')].filter((el) => (el as HTMLElement).offsetParent).map(box);
        const ends = [...document.querySelectorAll<SVGPathElement>('.tie')].map((path) => {
          const n = path.getTotalLength();
          const a = path.getPointAtLength(0);
          const b = path.getPointAtLength(n);
          return { n, ax: a.x, ay: a.y, bx: b.x, by: b.y };
        });
        return {
          w: innerWidth,
          h: innerHeight,
          tag: { l: t.left, t: t.top, r: t.right, b: t.bottom },
          over: lines.some((r) => t.left < r.right && t.right > r.left && t.top < r.bottom && t.bottom > r.top),
          ends,
        };
      });
      // Inside the window with room to spare, and below the masthead.
      expect(seen.tag.l).toBeGreaterThanOrEqual(8);
      expect(seen.tag.r).toBeLessThanOrEqual(seen.w - 8);
      expect(seen.tag.t).toBeGreaterThanOrEqual(56);
      expect(seen.tag.b).toBeLessThanOrEqual(seen.h - 8);
      expect(seen.over).toBe(false);
      // Three lines, each of some length, all meeting at one city that is well inside the window.
      expect(seen.ends).toHaveLength(3);
      for (const e of seen.ends) expect(e.n).toBeGreaterThan(40);
      const city = seen.ends[0]!;
      for (const e of seen.ends) expect(Math.hypot(e.bx - city.bx, e.by - city.by)).toBeLessThan(24);
      expect(city.bx).toBeGreaterThan(seen.w * 0.06);
      expect(city.bx).toBeLessThan(seen.w * 0.94);
      expect(city.by).toBeGreaterThan(64);
      expect(city.by).toBeLessThan(seen.h * 0.9);
    });
  });
}

// A phone held sideways: wider than it is tall, and far shorter than the height the Earth is given
// elsewhere. At that height the key and the search field began below the first screen, and the page
// opened on the Earth alone (the audit's second run, 2026-12-10). Both layouts are held to it, the
// wide one (844 by 390) and the phone's own in a window as short as a small phone gives with the
// browser's bar showing (667 by 331), from each of the three cities the page opens on.
for (const [w, h] of [[844, 390], [667, 331]] as const) {
  for (const zone of ['America/New_York', 'Europe/London', 'Asia/Hong_Kong']) {
    test.describe(`/ on a phone held sideways, ${w} by ${h}, from ${zone}`, () => {
      test.use({ timezoneId: zone });
      test('the key and the search field are on the first screen, and the label is clear of the masthead and the words', async ({ page }, info) => {
        test.skip(info.project.name !== 'phone', 'a phone on its side is still a phone');
        await holdEarth(page);
        await page.setViewportSize({ width: w, height: h });
        await page.goto('/', { waitUntil: 'networkidle' });
        await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
        const tag = page.locator('[data-earth-tag]');
        await expect(tag).toHaveClass(/is-on/, { timeout: 10000 });
        expect(['/new-york/', '/london/', '/hong-kong/']).toContain(await tag.getAttribute('href'));
        await page.waitForTimeout(2500);
        const seen = await page.evaluate(() => {
          type Box = { l: number; t: number; r: number; b: number };
          const box = (el: Element): Box => {
            const r = el.getBoundingClientRect();
            return { l: r.left, t: r.top, r: r.right, b: r.bottom };
          };
          const all = (q: string): Box[] => [...document.querySelectorAll<HTMLElement>(q)].filter((el) => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden').map(box);
          const t = box(document.querySelector('[data-earth-tag]')!);
          const over = (rs: Box[]): boolean => rs.some((r) => t.l < r.r && t.r > r.l && t.t < r.b && t.b > r.t);
          return {
            tag: t,
            key: box(document.querySelector('.earth__key')!),
            field: box(document.querySelector('.earth__in--find')!),
            mastBottom: document.querySelector('.mast')!.getBoundingClientRect().bottom,
            overMast: over(all('.mast__name, .mast__nav a, .mast__menu')),
            overWords: over(all('.earth__line, .earth__in--find')),
          };
        });
        // The key begins under the masthead and the search field ends inside the window.
        expect(seen.key.t).toBeGreaterThanOrEqual(seen.mastBottom);
        expect(seen.field.b).toBeLessThanOrEqual(h);
        // The label is inside the window, and on nothing in the masthead or the words.
        expect(seen.tag.l).toBeGreaterThanOrEqual(8);
        expect(seen.tag.r).toBeLessThanOrEqual(w - 8);
        expect(seen.tag.t).toBeGreaterThanOrEqual(56);
        expect(seen.tag.b).toBeLessThanOrEqual(h - 8);
        expect(seen.overMast).toBe(false);
        expect(seen.overWords).toBe(false);
      });
    });
  }
}

// ---------------------------------------------------------------------------------------------
// A page that arrives in pieces

// A browser paints whatever has arrived. Sent in pieces, a page showed its masthead alone for a
// frame and the city's name in the frame after: the name sits some 10 KB into a city page, behind
// the line drawing. The speed check reads a name painted after the first paint as one that waited
// for every font and script, and gave 2.4 s for a page it gives 1.06 s when it arrives whole. So
// the first frame waits for a marker at the end of the block that fills the first screen
// (`opened` in Base.astro).
type Paints = { __first: number; __largest: { at: number; el: Element | null }[] };

test.describe('a page that arrives in pieces', () => {
  // Only Chromium holds its first frame for the marker (link rel="expect"). Firefox and Safari's
  // engine paint what has arrived, so there the first frame can be the masthead alone (AUDIT.md).
  test.skip(({ browserName }) => browserName !== 'chromium', 'only Chromium waits for the marker');
  for (const path of ['/', '/london/', '/new-york/', '/london/safety/']) {
    test(`${path}: the first frame holds the whole opening, its name included`, async ({ page }) => {
      await page.addInitScript(() => {
        const w = window as unknown as Paints;
        w.__first = 0;
        w.__largest = [];
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) if (e.name === 'first-contentful-paint') w.__first = e.startTime;
        }).observe({ type: 'paint', buffered: true });
        new PerformanceObserver((list) => {
          for (const e of list.getEntries() as (PerformanceEntry & { element?: Element | null })[]) w.__largest.push({ at: e.startTime, el: e.element ?? null });
        }).observe({ type: 'largest-contentful-paint', buffered: true });
      });
      // The test server sends a file asked for with ?slowly 2,000 bytes at a time.
      await page.goto(`${path}?slowly`, { waitUntil: 'load' });
      await expect.poll(() => page.evaluate(() => (window as unknown as Paints).__largest.length)).toBeGreaterThan(0);
      await page.waitForTimeout(600);
      const seen = await page.evaluate(() => {
        const w = window as unknown as Paints;
        const markers = document.querySelectorAll('#opened');
        const opening = markers[0]?.parentElement;
        // The words in a form field (the front door's "your city") sit in the browser's own closed
        // shadow tree, so when they are the largest thing the entry names no element. Such an entry
        // is the opening's only if every field showing on the first screen is in the opening.
        const fields = [...document.querySelectorAll<HTMLElement>('input, textarea, select')].filter((f) => {
          const r = f.getBoundingClientRect();
          return r.width > 0 && r.height > 0 && r.top < innerHeight && r.bottom > 0 && getComputedStyle(f).visibility !== 'hidden';
        });
        const fieldIsOpening = fields.length > 0 && fields.every((f) => !!opening?.contains(f));
        return {
          first: w.__first,
          largest: w.__largest.map((l) => ({
            at: l.at,
            inside: l.el ? !!opening?.contains(l.el) : fieldIsOpening,
            text: l.el ? (l.el.textContent ?? '').replace(/\s+/g, ' ').trim().slice(0, 40) : '(the words in a form field)',
          })),
          waitsFor: document.querySelector('head > link[rel="expect"][blocking="render"]')?.getAttribute('href'),
          markers: markers.length,
          // The marker closes the opening block: nothing the visitor sees comes after it in there.
          last: !!opening && opening.lastElementChild === markers[0],
          shown: markers[0] ? getComputedStyle(markers[0]).display : '',
        };
      });
      // The page names the marker its first frame waits for, and the marker is there, once, unseen,
      // at the very end of the opening block.
      expect(seen.waitsFor).toBe('#opened');
      expect(seen.markers).toBe(1);
      expect(seen.last).toBe(true);
      expect(seen.shown).toBe('none');
      // Whatever the browser took for the largest thing on the first screen, it was painted in the
      // very first frame, and it is part of the opening.
      expect(seen.first).toBeGreaterThan(0);
      for (const l of seen.largest) expect(l.at, `"${l.text}" was painted after the first frame`).toBe(seen.first);
      expect(seen.largest.at(-1)?.inside).toBe(true);
    });
  }
});

// ---------------------------------------------------------------------------------------------
// The shell

test.describe('shell', () => {
  test('a page turn is a view transition that ends clean', async ({ page }) => {
    await page.goto('/new-york/');
    const link = page.locator('.score--open .stave__title a').first();
    const href = await link.getAttribute('href');
    await link.scrollIntoViewIfNeeded();
    await link.click();
    await page.waitForURL(`**${href}`);
    await expect(page.locator('html')).not.toHaveClass(/is-turning/, { timeout: 5000 });
    await expect(page.locator('h1')).toBeVisible();
    // No stock cursor follower, loader overlay or curtain is in the page.
    await expect(page.locator('.cursor, .loader, .curtain')).toHaveCount(0);
  });

  // Plain links between pages: each one turns the page and none throws. The turn used to be dropped
  // on some of them, with an uncaught "Transition was aborted because of invalid state".
  for (const [from, link, to] of [
    ['/', 'footer a[href="/london/"]', '/london/'],
    ['/new-york/', 'a[href="/new-york/safety/"]', '/new-york/safety/'],
    ['/new-york/housing/', 'nav.crumbs a', '/new-york/'],
    ['/new-york/', 'a.mast__home', '/'],
    ...OFFICIAL_ONLY.map((p) => [p, '.key__rest a', new RegExp(`^${p}[a-z_]+/$`)] as const),
    ['/gaziantep/', '.sofar__title a', /^\/gaziantep\/[a-z_]+\/$/],
  ] as const) {
    test(`a plain link from ${from} (${link}) turns the page with no error`, async ({ page }) => {
      test.skip(from === '/gaziantep/' && NO_LINE !== '/gaziantep/', NO_LINE_WHY);
      const errors: string[] = [];
      page.on('pageerror', (e) => errors.push(`${new URL(page.url()).pathname}: ${e.message}`));
      page.on('console', (m) => m.type() === 'error' && errors.push(`${new URL(page.url()).pathname}: ${m.text()}`));
      await page.addInitScript(() => {
        addEventListener('pagereveal', (e) => ((window as unknown as { __turn: boolean }).__turn = !!(e as Event & { viewTransition?: unknown }).viewTransition));
      });
      await page.goto(from, { waitUntil: 'load' });
      await page.waitForTimeout(1200);
      const a = page.locator(link).first();
      // On a phone the footer's city list is folded under "Show every city".
      if (link.startsWith('footer') && !(await a.isVisible())) {
        const all = page.locator('[data-cities-all]');
        await all.scrollIntoViewIfNeeded();
        await all.click();
      }
      await a.scrollIntoViewIfNeeded();
      await page.waitForTimeout(400);
      await a.click();
      await page.waitForURL((u) => (typeof to === 'string' ? u.pathname === to : to.test(u.pathname)));
      await expect(page.locator('h1')).toBeVisible();
      await expect(page.locator('html')).not.toHaveClass(/is-turning/, { timeout: 5000 });
      await page.waitForTimeout(800);
      expect(errors).toEqual([]);
      // Where the browser can turn pages at all, this one was turned.
      if (await page.evaluate(() => 'onpagereveal' in window)) expect(await page.evaluate(() => (window as unknown as { __turn: boolean }).__turn)).toBe(true);
    });
  }

  test('the city index opens from the masthead, holds focus and gives it back', async ({ page }) => {
    await page.goto('/new-york/safety/');
    const opener = page.locator('.mast [data-cities-open], .mast a[href="#cities"]').first();
    // On a phone the links are folded into one menu, and focus comes back to that menu.
    const menu = page.locator('.mast [data-menu]');
    const folded = await menu.isVisible();
    if (folded) await menu.click();
    await opener.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('#cities')).toBeVisible();
    expect(await page.locator('#cities a[href$="/"]').count()).toBeGreaterThanOrEqual(CITY_COUNT);
    await page.keyboard.press('Escape');
    await expect(folded ? menu : opener).toBeFocused();
  });

  // On a phone the footer's city index is folded under a find field: 131 rows in the large serif
  // were six screens at the foot of every page.
  test('on a phone the footer folds the city index under a find field, and unfolds it in place', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the index folds on a phone');
    await page.goto('/new-york/housing/');
    const foot = page.locator('#cities');
    const list = page.locator('#cities-list');
    const all = page.locator('[data-cities-all]');
    await all.scrollIntoViewIfNeeded();
    await expect(page.locator('[data-cities-q]')).toBeVisible();
    await expect(list).toBeHidden();
    await expect(all).toHaveAttribute('aria-expanded', 'false');
    // Folded, the whole footer is under two screens.
    const tall = await page.locator('footer').evaluate((el) => el.getBoundingClientRect().height / innerHeight);
    expect(tall).toBeLessThan(2);
    await all.click();
    await expect(all).toHaveAttribute('aria-expanded', 'true');
    await expect(all).toHaveText('Fold the list');
    await expect(list).toBeVisible();
    const rows = await list.locator('a').evaluateAll((els) => els.map((el) => el.getBoundingClientRect()).map((r) => [Math.round(r.left), r.height]));
    expect(rows.length).toBeGreaterThanOrEqual(CITY_COUNT);
    // Two columns of finger-height rows, inside the window.
    expect(new Set(rows.map((r) => r[0])).size).toBe(2);
    for (const r of rows) expect(r[1]).toBeGreaterThanOrEqual(44);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    await all.click();
    await expect(list).toBeHidden();
    await expect(foot).toBeVisible();
  });

  test('on a phone the find field narrows the list as you type, says when nothing matches, and Enter opens the first city', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    await page.goto('/rankings/');
    const q = page.locator('[data-cities-q]');
    await q.scrollIntoViewIfNeeded();
    const shown = () => page.locator('#cities-list li:not([hidden]) a').evaluateAll((els) => els.map((el) => el.getAttribute('href')));
    // Two letters find names with a word that starts with them, never a match inside a country.
    await q.fill('yo');
    const two = await shown();
    expect(two).toContain('/new-york/');
    // The names are read as written in the page, not as drawn (innerText). The list is left
    // unrendered until it nears the screen (content-visibility in styles/shell.css), and until the
    // browser has drawn its first frame after the field unfolds it, every name's innerText is ''.
    // On a busy runner that frame came after this read, and the check failed on an empty name.
    const found = page.locator('#cities-list li:not([hidden]) .cities__name');
    const names = await found.allTextContents();
    expect(names.length).toBeGreaterThan(0);
    for (const n of names) expect(n.toLowerCase().split(/[\s,.()'’-]+/).some((w) => w.startsWith('yo')), n).toBe(true);
    await expect(page.locator('#cities-list')).toBeVisible();
    // And the names found are drawn: this waits for that frame.
    await expect(found.first()).toHaveText(/\S/, { useInnerText: true });
    // Accents and case do not matter.
    await q.fill('NEW Y');
    expect(await shown()).toContain('/new-york/');
    await q.fill('zzzq');
    expect(await shown()).toEqual([]);
    const none = page.locator('[data-cities-none]');
    await expect(none).toBeVisible();
    await expect(none.locator('a')).toHaveAttribute('href', '/find/');
    await q.fill('');
    await expect(none).toBeHidden();
    expect((await shown()).length).toBeGreaterThanOrEqual(CITY_COUNT);
    await q.fill('new york');
    await q.press('Enter');
    await page.waitForURL('**/new-york/');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('on a phone without script the find field is hidden and the link unfolds the whole index', async ({ browser, baseURL }, info) => {
    test.skip(info.project.name !== 'phone', 'the index folds on a phone');
    const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 660 }, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    await page.goto(baseURL + '/about/');
    await expect(page.locator('[data-cities-q]')).toBeHidden();
    await expect(page.locator('#cities-list')).toBeHidden();
    await page.locator('[data-cities-all]').click();
    await expect(page.locator('#cities-list')).toBeVisible();
    expect(await page.locator('#cities-list a:visible').count()).toBeGreaterThanOrEqual(CITY_COUNT);
    // The masthead's links stay inside the window at the narrowest phone.
    await page.setViewportSize({ width: 320, height: 568 });
    const right = await page.locator('.mast__nav a').evaluateAll((els) => Math.max(...els.map((el) => el.getBoundingClientRect().right)));
    expect(right).toBeLessThanOrEqual(320);
    await context.close();
  });

  // Break pass of the phone revision: what a visitor really types. A name in plain letters (Lodz,
  // Wroclaw, Diyarbakir: letters NFD leaves whole), a city's name in its own language (Hong Kong's two
  // characters), and Enter pressed to finish a word in an input method.
  const typed = (s: string): string =>
    s
      .normalize('NFD')
      .replace(/[̀-ͯ]/g, '')
      .replace(/[łŁ]/g, 'l')
      .replace(/ı/g, 'i')
      .replace(/[øØ]/g, 'o')
      .replace(/[đĐðÐ]/g, 'd')
      .replace(/ß/g, 'ss')
      .replace(/[æÆ]/g, 'ae')
      .replace(/[œŒ]/g, 'oe');
  test('on a phone the find field finds every city by its name in plain letters and by its name in its own language', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    await page.goto('/about/');
    const q = page.locator('[data-cities-q]');
    await q.scrollIntoViewIfNeeded();
    const shown = () => page.locator('#cities-list li:not([hidden]) a').evaluateAll((els) => els.map((el) => el.getAttribute('href')));
    const all: { id: string; name: string; name_local?: string | null }[] = JSON.parse(readFileSync(new URL('../../data/cities.json', import.meta.url), 'utf8')).cities;
    const missed: string[] = [];
    for (const c of all.filter((c) => listed(c as never))) {
      const tries = [typed(c.name), ...(c.name_local && c.name_local !== c.name ? [c.name_local] : [])];
      for (const t of tries) {
        await q.fill(t);
        if (!(await shown()).includes(`/${c.id}/`)) missed.push(`${c.id} as "${t}"`);
      }
    }
    expect(missed).toEqual([]);
    await expect(page.locator('[data-cities-none]')).toBeHidden();
  });

  test('on a phone Enter that finishes a word in an input method does not open a city', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    await page.goto('/about/');
    const q = page.locator('[data-cities-q]');
    await q.scrollIntoViewIfNeeded();
    await q.fill('hong');
    await q.evaluate((el) => el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', keyCode: 229, isComposing: true, bubbles: true, cancelable: true })));
    await page.waitForTimeout(600);
    expect(new URL(page.url()).pathname).toBe('/about/');
    await expect(q).toHaveValue('hong');
  });

  test('on a phone a page opened at #cities shows the index unfolded, and its link folds it', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the index folds on a phone');
    await page.goto('/about/#cities');
    const list = page.locator('#cities-list');
    const all = page.locator('[data-cities-all]');
    await expect(list).toBeVisible();
    await expect(all).toHaveAttribute('aria-expanded', 'true');
    await expect(all).toHaveText('Fold the list');
    await all.click();
    await expect(list).toBeHidden();
    await expect(all).toHaveAttribute('aria-expanded', 'false');
    await expect(all).toHaveText('Show every city');
  });

  test('on a phone Escape in the find field over the page clears the field first, and the list it leaves behind is whole', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    await page.goto('/about/');
    await page.locator('[data-menu]').click();
    await page.locator('[data-cities-open]').first().click();
    const panel = page.locator('#cities');
    await expect(panel).toHaveClass(/is-open/);
    const q = page.locator('[data-cities-q]');
    await q.fill('par');
    await expect(page.locator('#cities-list li[data-k]:not([hidden])')).not.toHaveCount(CITY_COUNT);
    await q.press('Escape');
    await expect(q).toHaveValue('');
    await expect(panel).toHaveClass(/is-open/);
    await expect(page.locator('#cities-list li[data-k]:not([hidden])')).toHaveCount(CITY_COUNT);
    await q.press('Escape');
    await expect(panel).not.toHaveClass(/is-open/);
    await expect(panel).not.toHaveClass(/is-finding/);
    await expect(page.locator('#cities-list')).toBeHidden();
    await expect(page.locator('[data-cities-all]')).toBeVisible();
  });

  test('on a desktop the city index is not folded and has no find field', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a desktop width');
    await page.goto('/about/');
    await expect(page.locator('[data-cities-q]')).toBeHidden();
    await expect(page.locator('[data-cities-all]')).toBeHidden();
    await page.locator('#cities-list').scrollIntoViewIfNeeded();
    await expect(page.locator('#cities-list')).toBeVisible();
  });

  // The words people type for a country find its cities (config/country-words.ts), and the list's
  // two A to Z runs are named on a phone.
  test('on a phone the find field knows a country by the words people type, and the list names its two runs', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    const of = (name: string) => (CITIES as unknown as { id: string; country: { name: string } }[]).filter((c) => c.country.name === name && listed(c as never)).map((c) => `/${c.id}/`);
    await page.goto('/limits/');
    const q = page.locator('[data-cities-q]');
    await q.scrollIntoViewIfNeeded();
    const shown = () => page.locator('#cities-list li[data-k]:not([hidden]) a').evaluateAll((els) => els.map((el) => el.getAttribute('href')).sort());
    for (const [typed, country] of [['turkey', 'Turkiye'], ['uk', 'United Kingdom'], ['usa', 'United States'], ['russia', 'Russian Federation']] as const) {
      const want = of(country);
      if (!want.length) continue;
      await q.fill(typed);
      const got = await shown();
      for (const w of want) expect(got, `"${typed}" finds ${w}`).toContain(w);
    }
    // While finding, the matches are one list with no run names.
    await expect(page.locator('#cities-list .cities__group:visible')).toHaveCount(0);
    await q.fill('');
    // Focus on the field has already unfolded the list.
    await expect(page.locator('[data-cities-all]')).toHaveAttribute('aria-expanded', 'true');
    const groups = page.locator('#cities-list .cities__group');
    if ((await groups.count()) > 0) {
      await expect(groups).toHaveCount(2);
      await expect(groups.first()).toBeVisible();
      await expect(groups.first()).toHaveText('With news or search');
      await expect(groups.nth(1)).toHaveText('Official figures only');
    }
  });

  // Break pass of the design review's fixes: two letters find a country only by a short name of its
  // own (UK, US), never by a small word inside a longer one ("of" in "united states of america").
  test('on a phone two letters find a country by its own short name, not by a word inside a longer name', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    const us = (CITIES as unknown as { id: string; country: { name: string } }[]).filter((c) => c.country.name === 'United States' && listed(c as never)).map((c) => `/${c.id}/`);
    await page.goto('/limits/');
    const q = page.locator('[data-cities-q]');
    await q.scrollIntoViewIfNeeded();
    const shown = () => page.locator('#cities-list li[data-k]:not([hidden]) a').evaluateAll((els) => els.map((el) => el.getAttribute('href')));
    await q.fill('of');
    expect(await shown()).toEqual([]);
    await expect(page.locator('[data-cities-none]')).toBeVisible();
    if (us.length) {
      await q.fill('us');
      expect((await shown()).sort()).toEqual(expect.arrayContaining(us));
    }
  });

  test('on a phone the footer field rises above where the keyboard opens, and the index over the page brings both columns in together', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the find field is a phone\'s');
    await page.goto('/about/');
    const q = page.locator('[data-cities-q]');
    // The field near the foot of the screen, where a keyboard would cover what it finds.
    await q.evaluate((el) => window.scrollBy(0, el.getBoundingClientRect().bottom - innerHeight + 20));
    await q.focus();
    await page.waitForTimeout(1200);
    const top = await q.evaluate((el) => el.getBoundingClientRect().top / innerHeight);
    expect(top).toBeLessThan(0.3);
    await q.blur();
    await page.locator('[data-menu]').click();
    await page.locator('[data-cities-open]').first().click();
    await expect(page.locator('#cities')).toHaveClass(/is-open/);
    // Names side by side wait about the same time: their delay follows the row on the screen, not the
    // place in the list (the second column's names waited for the whole first column).
    const rows = await page.locator('#cities-list li').evaluateAll((els) => els.filter((el) => el.getClientRects().length && el.getBoundingClientRect().top < innerHeight).map((el) => ({ left: el.getBoundingClientRect().left, wait: parseFloat(getComputedStyle(el).animationDelay) })));
    const left = Math.min(...rows.map((r) => r.left));
    const right = rows.filter((r) => r.left > left + 50);
    expect(right.length).toBeGreaterThan(0);
    expect(Math.min(...right.map((r) => r.wait))).toBeLessThan(0.3);
    expect(Math.max(...right.map((r) => r.wait))).toBeLessThanOrEqual(Math.max(...rows.filter((r) => r.left <= left + 50).map((r) => r.wait)) + 0.05);
  });

  test('on a phone Status keeps its column names in view and its first column in place, with finger-height rows', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    await page.goto('/status/');
    const again = page.locator('.st-table .st-again');
    expect(await again.count()).toBeGreaterThan(0);
    await expect(again.first()).toBeVisible();
    await expect(again.first()).toHaveAttribute('aria-hidden', 'true');
    // The repeated names are the header's own.
    const head = await page.locator('.st-table thead th').allInnerTexts();
    const rep = await again.first().locator('td').allInnerTexts();
    expect(rep.slice(1)).toEqual(head.slice(1));
    const corner = page.locator('.st-table thead th').first();
    const before = (await corner.boundingBox())!.x;
    await page.locator('.st-scroll').evaluate((el) => (el.scrollLeft = 200));
    expect(Math.abs((await corner.boundingBox())!.x - before)).toBeLessThan(1);
    const tall = await page.locator('.st-table tbody th[scope="row"] a').evaluateAll((els) => els.slice(0, 20).map((el) => el.getBoundingClientRect().height));
    for (const h of tall) expect(h).toBeGreaterThanOrEqual(44);
  });

  test('on a phone Find starts its list of countries just under the field', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    for (const [w, h] of [[320, 460], [393, 659], [430, 739]] as const) {
      await page.setViewportSize({ width: w, height: h });
      await page.goto('/find/', { waitUntil: 'networkidle' });
      const gap = await page.evaluate(() => document.querySelector('.dir__h')!.getBoundingClientRect().top - document.querySelector('[data-find-q]')!.getBoundingClientRect().bottom);
      expect(gap, `${w} by ${h}`).toBeLessThan(120);
    }
  });

  test('on a phone each city on Alignment ends with the way back to the list of cities', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    await page.goto('/alignment/');
    const back = page.locator('.al-back a');
    expect(await back.count()).toBe(await page.locator('section.pg-block[id] .al-table').count());
    await expect(back.first()).toHaveAttribute('href', '#cities-here');
    await expect(page.locator('#cities-here')).toHaveCount(1);
    await back.nth(3).scrollIntoViewIfNeeded();
    expect((await back.nth(3).boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await back.nth(3).click();
    await expect(page.locator('#cities-here')).toBeInViewport();
  });

  test('on a phone a city page\'s short answers read as one line of words each, and the held name fades what passes under it', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    for (const path of [...OFFICIAL_ONLY, '/new-york/']) {
      await page.goto(path);
      // Every wrapped line of a link starts at the link's own left edge: the words are not split
      // into columns.
      const split = await page.locator('.colophon__links a').evaluateAll((els) =>
        els.flatMap((a) => {
          const left = a.getBoundingClientRect().left;
          const r = document.createRange();
          r.selectNodeContents(a);
          const lines = new Map<number, number>();
          for (const b of r.getClientRects()) lines.set(Math.round(b.top), Math.min(lines.get(Math.round(b.top)) ?? Infinity, b.left));
          return [...lines.values()].filter((x) => x - left > 2).length ? [a.textContent!.trim().slice(0, 40)] : [];
        }),
      );
      expect(split, path).toEqual([]);
    }
    const fade = await page.locator('.score--open .stave__title').first().evaluate((el) => parseFloat(getComputedStyle(el, '::after').height));
    expect(fade).toBeGreaterThanOrEqual(19.5);
  });

  test('without script the sound switch is not shown', async ({ browser, baseURL }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(baseURL + '/new-york/');
    await expect(page.locator('.foot .sound')).toBeHidden();
    await context.close();
  });

  // Both states: in preview every city has a page; once the gates are frozen a city with nothing
  // published has none (the host's 404), and none of the pages left says it has no line to draw.
  test('a city has a page exactly when it has something to show', async ({ request }, info) => {
    test.skip(info.project.name !== 'desktop', 'the files are the same for every window');
    for (const c of CITIES) {
      const res = await request.get(`/${c.id}/`);
      expect(res.status(), c.id).toBe(listed(c) ? 200 : 404);
      if (FROZEN && listed(c)) expect(await res.text(), c.id).not.toContain('No line to draw yet');
    }
  });

  // Once the gates are frozen, nothing left on the site may lead to a city that has no page: no
  // link on any built page, no entry in the find list, no light on the globe that opens a page,
  // and no issue page under the city. Every built page is read from the folder the server serves.
  test('nothing on the site leads to a city that has no page', async ({ request }, info) => {
    test.skip(info.project.name !== 'desktop', 'the files are the same for every window');
    const gone = CITIES.filter((c) => !listed(c)).map((c) => c.id);
    test.skip(!gone.length, 'every city has a page while the gates are open');
    const dist = new URL('../dist/', import.meta.url);
    const link = new RegExp(`href="/(?:${gone.join('|')})/`);
    const built = (readdirSync(dist, { recursive: true }) as string[]).filter((f) => f.endsWith('.html'));
    expect(built.length).toBeGreaterThan(CITY_COUNT);
    for (const f of built) expect(link.test(readFileSync(new URL(f, dist), 'utf8')), `${f} links to a city with no page`).toBe(false);
    const find: string[][] = JSON.parse(readFileSync(new URL('find.json', dist), 'utf8'));
    expect(find.map((row) => row[1]).filter((path) => gone.includes(path.split('/')[0]))).toEqual([]);
    const lights: { pages: { id: string }[] } = JSON.parse(readFileSync(new URL('globe/lights.json', dist), 'utf8'));
    expect(lights.pages.map((p) => p.id).sort()).toEqual(CITIES.filter(listed).map((c) => c.id).sort());
    for (const id of gone) expect((await request.get(`/${id}/safety/`)).status(), `/${id}/safety/`).toBe(404);
  });

  test('the sound switch is in the footer and off until asked for', async ({ page }) => {
    await page.goto('/new-york/', { waitUntil: 'networkidle' });
    const sound = page.locator('footer [data-sound]').first();
    await sound.scrollIntoViewIfNeeded();
    await expect(sound).toBeVisible();
    await expect(sound).toHaveAttribute('aria-pressed', 'false');
  });
});

// ---------------------------------------------------------------------------------------------
// Pages at scale (Thread 8)

test.describe('short answers', () => {
  test('the answer is one of the fixed words and its figures are traced', async ({ page }) => {
    for (const path of QUESTION_PAGES) {
      await page.goto(path);
      const word = (await text(page, '.qa__word')).replace(/\.$/, '');
      expect(['Yes', 'Slightly', 'No change', 'No, slightly down', 'No, down', 'Not clearly', 'Mixed'], `${path} answers "${word}"`).toContain(word);
      // Every figure in the answer comes from a data file.
      expect(await page.locator('.qa data[data-trace]').count(), path).toBeGreaterThan(0);
      // The chart is the official line alone: a question is answered by the figure.
      await expect(page.locator('.voice--news, .voice--search')).toHaveCount(0);
    }
  });

  test('a small count gets no firm answer, and the page says why', async ({ page }) => {
    // Sevilla's murders are a handful a year: the change is inside the range of chance.
    await page.goto('/sevilla/are-murders-and-violent-deaths-going-up/');
    expect(await text(page, '.qa__word')).toBe('Not clearly.');
    expect(await text(page, '.qa')).toMatch(/chance|usual/);
    // With no rise or fall called, the sentence gives both figures and no direction word.
    expect(await text(page, '.qa__say')).not.toMatch(/\b(up|down)( slightly)? from\b/);
    expect(await text(page, '.qa__say')).toMatch(/against/);
  });

  test('the answer word keeps to one line on a wide screen', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a phone may wrap it');
    for (const width of [1024, 1440, 2560]) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto('/new-york/are-more-people-staying-in-city-shelters/');
      const lines = await page.locator('.qa__word').evaluate((el) => {
        const r = document.createRange();
        r.selectNodeContents(el);
        return new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size;
      });
      expect(lines, `${width} px`).toBe(1);
    }
  });

  test('each open stave with a short answer ends its reading with a link to it', async ({ page }) => {
    if (OFFICIAL_CITY) {
      await page.goto(OFFICIAL_ONLY[0]);
      await expect(page.locator(`.reading__q[href$="${OFFICIAL_ONLY[0]}is-unemployment-going-up/"]`)).toHaveCount(1);
    }
    await page.goto('/new-york/');
    const links = await page.locator('.reading__q').evaluateAll((els) => els.map((el) => el.getAttribute('href')));
    expect(links.length).toBeGreaterThanOrEqual(3);
    for (const href of links) expect(href).toMatch(/^\/new-york\/[a-z-]+-going-up\/$|^\/new-york\/[a-z-]+\/$/);
  });

  test('the city page and the issue page link to the answer', async ({ page }) => {
    await page.goto('/new-york/');
    await expect(page.locator(`a[href$="${QUESTION_PAGES[0]}"]`).first()).toBeAttached();
    await page.goto('/new-york/cost_of_living/');
    await expect(page.locator(`.short a[href$="${QUESTION_PAGES[0]}"]`)).toHaveCount(1);
  });
});

test.describe('rankings', () => {
  test('a ranking lists at least three cities, worst first, with no rank numbers', async ({ page }) => {
    await page.goto(RANKING_PAGES[1]);
    const values = await page.locator('.rank__v data[data-trace]').evaluateAll((els) => els.map((el) => Number(el.getAttribute('value'))));
    expect(values.length).toBeGreaterThanOrEqual(3);
    const lowestFirst = (await text(page, '.pg-lede')).includes('lowest first');
    const sorted = [...values].sort((a, b) => (lowestFirst ? a - b : b - a));
    expect(values).toEqual(sorted);
    // Places are not numbered: the order is shown by the list itself.
    expect(await page.locator('.rank__rows').evaluate((el) => getComputedStyle(el).listStyleType)).toBe('none');
  });

  test('every first sentence names its measure in words, with no stored unit or span', async ({ page }) => {
    await page.goto('/rankings/unemployment-rate-united-kingdom/');
    const lede = await text(page, '.pg-lede');
    expect(lede).toMatch(/^The share of the workforce out of work over the twelve months to June \d{4}/);
    expect(lede).not.toMatch(/economically active|Jul \d{4}-/);
  });

  test('the lede states who is in the list, and boroughs are not ranked as cities', async ({ page }) => {
    await page.goto(RANKING_PAGES[1]);
    expect(await text(page, '.pg-lede')).toMatch(/measured another way and listed below\.|Every city on this site in .* is here\./);
    for (const borough of ['brooklyn', 'manhattan', 'queens', 'the-bronx', 'staten-island']) await expect(page.locator(`.rank a[href$="/${borough}/"]`)).toHaveCount(0);
  });

  test('arriving from a city marks its row, and the whole row is one tap target', async ({ page }) => {
    // Chicago while its rents are in the list; otherwise the first city in the list. Whether they
    // should be is read from the data, not from the page: Chicago may be out of the rows only
    // where the data hides its rent figure (past its expected update, on 3 February 2027 if the
    // month's download fails), or where the page itself lists it among the cities with no figure
    // for the period ranked. A list that drops it for no reason fails here.
    await page.goto('/rankings/rents/');
    const ranked = (await page.locator('li.rank__row#c-chicago').count()) > 0;
    if (!ranked) {
      const chicago = CITIES.find((c) => c.id === 'chicago');
      const inData = !!chicago && listed(chicago) && officialShown(chicago).includes('housing');
      const saidMissing = (await page.locator('.rank__miss#c-chicago').count()) > 0;
      expect(inData && !saidMissing, 'Chicago’s rent figure is shown in the data, and the rents ranking leaves the city out without saying so').toBe(false);
    }
    const id = ranked ? 'chicago' : (await page.locator('li.rank__row[id^="c-"]').first().getAttribute('id'))!.slice(2);
    await page.goto(`/rankings/rents/#c-${id}`);
    const row = page.locator(`#c-${id}`);
    expect(await row.evaluate((el) => el.matches(':target'))).toBe(true);
    const box = await row.boundingBox();
    expect(box!.height).toBeGreaterThanOrEqual(44);
    // The row's link covers the row: a tap in its right half lands on the city.
    const hit = await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.closest('a')?.getAttribute('href'), [box!.x + box!.width * 0.75, box!.y + box!.height / 2]);
    expect(hit).toMatch(new RegExp(`/${id}/`));
  });
});

test.describe('/methods/ the stave that assembles itself', () => {
  test('scrolling to the end draws every part and turns the units into the staff', async ({ page }) => {
    await page.goto('/methods/', { waitUntil: 'networkidle' });
    const parts = await page.locator('[data-asm] [data-step]').count();
    expect(parts).toBeGreaterThanOrEqual(3);
    // The last part waits to be read.
    const before = await page.locator('[data-asm]').evaluate((el, n) => getComputedStyle(el).getPropertyValue(`--p${n}`).trim(), parts);
    expect(Number(before || 0)).toBe(0);
    await page.locator('[data-asm] [data-step]').last().scrollIntoViewIfNeeded();
    // Scrolled by the page itself: a phone's Safari engine has no mouse wheel to turn.
    await page.evaluate(() => window.scrollBy(0, 600));
    await page.waitForTimeout(400);
    const p = await page.locator('[data-asm]').evaluate((el, n) => Array.from({ length: n }, (_, i) => Number(getComputedStyle(el).getPropertyValue(`--p${i + 1}`))), parts);
    expect(p.every((v) => v === 1), p.join(', ')).toBe(true);
    expect(Number(await page.locator('.asm__staff').evaluate((el) => getComputedStyle(el).opacity))).toBe(1);
  });

  test('with reduced motion a part is in or out, never part way', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/methods/', { waitUntil: 'networkidle' });
    for (const step of [0, 1, 2]) {
      await page.locator('[data-asm] [data-step]').nth(step).scrollIntoViewIfNeeded();
      await page.waitForTimeout(200);
      const p = await page.locator('[data-asm]').evaluate((el) => [1, 2, 3, 4, 5, 6].map((i) => getComputedStyle(el).getPropertyValue(`--p${i}`).trim()).filter(Boolean).map(Number));
      expect(p.every((v) => v === 0 || v === 1), p.join(', ')).toBe(true);
    }
  });

  test('without script the drawing is the finished stave', async ({ browser, baseURL }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(baseURL + '/methods/');
    await expect(page.locator('.asm__units')).toBeHidden();
    expect(Number(await page.locator('.asm__staff').evaluate((el) => getComputedStyle(el).opacity))).toBe(1);
    const clipped = await page.locator('.asm__wipe').evaluateAll((els) => els.filter((el) => getComputedStyle(el).clipPath !== 'none').length);
    expect(clipped).toBe(0);
    await context.close();
  });
});

// Types a query and reads the results it produced, once the search index has loaded and answered
// that query (the results list names the words it answers). Reading straight after typing raced
// the index on a slow machine.
const findHrefs = async (page: Page, q: string): Promise<string[]> => {
  await page.locator('[data-find-q]').fill(q);
  const list = page.locator('[data-find-results]');
  await expect(list).toHaveAttribute('data-find-for', q);
  return list.locator('a').evaluateAll((els) => els.map((el) => el.getAttribute('href') ?? ''));
};

test.describe('/find/ site search', () => {
  test('a few letters find the city, and Enter goes to the first result', async ({ page }) => {
    await page.goto('/find/', { waitUntil: 'networkidle' });
    await page.locator('[data-find-q]').fill('chic');
    await expect(page.locator('[data-find-results] a').first()).toHaveAttribute('href', /\/chicago\/$/);
    await page.locator('[data-find-q]').press('Enter');
    await expect(page).toHaveURL(/\/chicago\/$/);
  });

  test('everyday words find the pages, and the count is spoken', async ({ page }) => {
    await page.goto('/find/', { waitUntil: 'networkidle' });
    for (const [q, city, issue] of [
      ['new york crime', 'new-york', 'safety'],
      ['chicago jobs', 'chicago', 'economy'],
    ]) {
      const hrefs = await findHrefs(page, q);
      expect(hrefs.some((h) => h.endsWith(`/${city}/${issue}/`)), `${q}: ${hrefs.join(' ')}`).toBe(true);
      await expect(page.locator('[data-find-status]')).toHaveText(/pages? found/);
    }
  });

  test('short names, other names and one slip still find the city; nothing found offers a way on', async ({ page }) => {
    await page.goto('/find/', { waitUntil: 'networkidle' });
    for (const [q, city] of [
      ['nyc', 'new-york'],
      ['köln', 'koln'],
      ['cologne', 'koln'],
      ['chigago', 'chicago'],
      ['safest city new york', 'new-york'],
    ]) {
      const hrefs = await findHrefs(page, q);
      expect(hrefs.some((h) => h.startsWith(`/${city}/`)), `${q}: ${hrefs.join(' ')}`).toBe(true);
    }
    // A slip is forgiven against a whole word only: "best" is not Boston, "house" is not Houston.
    for (const [q, not] of [
      ['best city', '/boston/'],
      ['house prices', '/houston/are-prices-going-up/'],
    ]) {
      const hrefs = await findHrefs(page, q);
      expect(hrefs.some((h) => h.startsWith(not)), `${q}: ${hrefs.join(' ')}`).toBe(false);
    }
    await findHrefs(page, 'zzqx');
    await expect(page.locator('[data-find-status] a[href$="/rankings/"]')).toHaveCount(1);
    await expect(page.locator('[data-find-all]')).toBeVisible();
  });

  test('a name typed as one word, a forgiven slip said, own names first, and no guess at "worst"', async ({ page }) => {
    await page.goto('/find/', { waitUntil: 'networkidle' });
    expect((await findHrefs(page, 'hongkong')).some((h) => h.startsWith('/hong-kong/'))).toBe(true);
    expect((await findHrefs(page, 'newyork')).some((h) => h.startsWith('/new-york/'))).toBe(true);
    await findHrefs(page, 'essex');
    expect(await text(page, '[data-find-status]')).toMatch(/close spelling/);
    expect((await findHrefs(page, 'roma'))[0]).toBe('/rome/');
    expect(await findHrefs(page, 'worst city')).toEqual([]);
  });

  test('on a phone the directory is folded by country', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    await page.goto('/find/', { waitUntil: 'networkidle' });
    expect(await page.locator('[data-dir-group][open]').count()).toBe(0);
    expect(await page.locator('[data-dir-group]').count()).toBeGreaterThan(5);
  });

  test('without script it is the full directory', async ({ browser, baseURL }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(baseURL + '/find/');
    await expect(page.locator('[data-find]')).toBeHidden();
    expect(await page.locator('[data-find-all] a').count()).toBeGreaterThan(CITY_COUNT);
    await context.close();
  });
});

test.describe('figures already published as twelve months', () => {
  // A series whose every value already covers twelve months (window_months 12) is used as
  // published: never averaged again (rescore 3 found four overlapping years averaged into one).
  const root = new URL('../../data/official/', import.meta.url);
  const windowed = readdirSync(root).flatMap((city) =>
    readdirSync(new URL(`${city}/`, root)).flatMap((f) => {
      const d = JSON.parse(readFileSync(new URL(`${city}/${f}`, root), 'utf8'));
      const ind = d.indicator ?? {};
      return ind.frequency !== 'A' && (ind.window_months ?? 0) >= 12 && d.published && d.components?.[0]?.facts?.latest ? [{ city, issue: f.replace(/\.json$/, ''), latest: d.components[0].facts.latest.value as number }] : [];
    }),
  );

  test('every such series leads its issue page with the published figure', async ({ page }) => {
    expect(windowed.length).toBeGreaterThanOrEqual(5);
    for (const w of windowed) {
      await page.goto(`/${w.city}/${w.issue}/`);
      const words = await text(page, 'main');
      expect(words, `${w.city} ${w.issue}`).toContain(w.latest.toFixed(1));
      expect(words, `${w.city} ${w.issue}`).toMatch(/over the twelve months to/);
    }
  });

  test('every published, current series compares its figure or says why not', async ({ request }) => {
    // A figure alone, with no year before and no reason, is what a missing month used to leave
    // (BLS has no October 2025: 32 US cities, rescore 4).
    const root = new URL('../../data/official/', import.meta.url);
    let seen = 0;
    for (const city of readdirSync(root)) {
      for (const f of readdirSync(new URL(`${city}/`, root))) {
        const d = JSON.parse(readFileSync(new URL(`${city}/${f}`, root), 'utf8'));
        if (!d.published || d.freshness?.stale) continue;
        const res = await request.get(`/${city}/${f.replace(/\.json$/, '')}/`);
        if (res.status() !== 200) continue;
        const says = /<div class="ihead__says".*?<\/p>/s.exec(await res.text())?.[0].replace(/<[^>]+>/g, ' ') ?? '';
        seen++;
        expect(says, `${city} ${f}`).toMatch(/from|against|the same as|not set against|is not given|cannot be|after a (rise|fall)/);
      }
    }
    expect(seen).toBeGreaterThan(300);
  });

  test('a twelve-month average with a month left out still compares, and says so', async ({ page }) => {
    await page.goto('/new-york/is-unemployment-going-up/');
    expect(await text(page, '.qa')).toMatch(/the year before \(one of its months has no figure\)/);
  });

  test("Liverpool's answer and the UK ranking follow the publisher's figures", async ({ page }) => {
    await page.goto('/liverpool/is-unemployment-going-up/');
    expect(await text(page, '.qa')).toMatch(/^Yes\. 5\.9% .* up from 5\.4%/);
    await page.goto('/rankings/unemployment-rate-united-kingdom/');
    const names = await page.locator('.rank a').allTextContents();
    expect(names.slice(0, 5).map((n) => n.trim())).toEqual(['Glasgow', 'Birmingham', 'Liverpool', 'Sheffield', 'Leeds']);
  });
});

test.describe('rounding', () => {
  test('a figure rounds half away from zero, from its decimal form', () => {
    // Twelve rates summing to 64.2 average 5.349999… in binary: as stored, Intl prints 5.3.
    const ny = [5.7, 5.7, 5.7, 5.8, 5.7, 5.6, 5.4, 5.3, 5.0, 4.8, 4.8, 4.7];
    const mean = ny.reduce((a, b) => a + b, 0) / ny.length;
    expect(mean).toBeLessThan(5.35);
    expect(formatNumber(mean, 1)).toBe('5.4');
    expect(roundHalfAway(-2.5, 0)).toBe(-3);
    expect(roundHalfAway(0.125, 2)).toBe(0.13);
    expect(roundHalfAway(1.005, 2)).toBe(1.01);
    expect(roundHalfAway(94746.5, 0)).toBe(94747);
    expect(roundHalfAway(5.34, 1)).toBe(5.3);
    expect(formatNumber(1234567.891, 0)).toBe('1,234,568');
    expect(formatNumber(0.00012345, 2)).toBe('0.00');
  });

  test("New York's unemployment answer prints its 12-month average rounded from the data", async ({ page }) => {
    // The monthly refresh adds months, so the figure is read from the data file, not pinned.
    // (The half-way case, twelve rates summing to 64.2, is pinned in the test above.)
    const doc = JSON.parse(readFileSync(new URL('../../data/official/new-york/economy.json', import.meta.url), 'utf8'));
    const values: number[] = doc.components[0].values.slice(-12).map((v: { value: number }) => v.value);
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    await page.goto('/new-york/is-unemployment-going-up/');
    const shown = page.locator('.qa data').first();
    expect(Number(await shown.getAttribute('value'))).toBeCloseTo(mean, 9);
    expect(await text(page, '.qa')).toContain(`${formatNumber(mean, 1)}%`);
  });
});

test.describe('breaks in a series', () => {
  test('a change of definition is not compared anywhere, and the chart marks it', async ({ page, request }) => {
    // Munich's murders: 45 then 10, counting different things (official/munich/safety.json breaks).
    expect((await request.get('/munich/are-murders-and-violent-deaths-going-up/')).status()).toBe(404);
    await page.goto('/munich/safety/');
    expect(await text(page, 'main')).toMatch(/not set against the year before/);
    await expect(page.locator('.brk--cut').first()).toBeAttached();
    await page.goto('/munich/');
    expect(await page.locator('#safety .stave__body').evaluate((el) => el.textContent ?? '')).not.toMatch(/(up|down)( slightly)? from/);
  });

  test('every official series: no comparison across a cut, no direction across any other break', async ({ request }) => {
    // Walks every official data file, so a new series with a break inside its comparison fails
    // here before it reaches a page (rescore 3). The months read: a yearly figure, its year and the
    // one before; a twelve-month figure (averaged or as published), the 24 months behind it; a
    // change on a year earlier, its month and the same month a year before.
    const root = new URL('../../data/official/', import.meta.url);
    const month = (s: string, last: boolean): number => {
      const [y, r] = s.split('-');
      const q = r && /^Q([1-4])$/.exec(r);
      const m = !r ? (last ? 12 : 1) : q ? (Number(q[1]) - 1) * 3 + (last ? 3 : 1) : Number(r);
      return Number(y) * 12 + m - 1;
    };
    const CUT = ['definition', 'method', 'geography'];
    const EVENT = ['behavior', 'event'];
    let checked = 0;
    for (const city of readdirSync(root)) {
      for (const f of readdirSync(new URL(`${city}/`, root))) {
        const d = JSON.parse(readFileSync(new URL(`${city}/${f}`, root), 'utf8'));
        const ind = d.indicator ?? {};
        const vals = (d.components?.[0]?.values ?? []).filter((v: { value: number | null }) => v.value !== null);
        if (!d.published || !vals.length) continue;
        const hi = month(vals[vals.length - 1].period_end.slice(0, 7), false);
        const lo = ind.worse_when === 'faster' || ind.frequency === 'A' ? hi - 12 : hi - 23;
        const inside = ((d.breaks ?? []) as { start: string; end: string | null; kind?: string }[])
          .filter((b) => !EVENT.includes(b.kind ?? 'series'))
          .map((b) => ({ kind: b.kind ?? 'series', t: month(b.start, false), end: b.end ? month(b.end, true) : undefined }))
          .filter((b) => (b.end === undefined ? b.t > lo && b.t <= hi : b.t <= hi && b.end >= lo));
        if (!inside.length) continue;
        const issue = f.replace(/\.json$/, '');
        const res = await request.get(`/${city}/${issue}/`);
        if (res.status() !== 200) continue;
        const html = await res.text();
        const q = /<ul class="short"[^>]*>.*?<a href="([^"]+)"/s.exec(html)?.[1];
        const cut = inside.some((b) => CUT.includes(b.kind) && b.t > lo && b.t <= hi);
        checked++;
        if (cut) {
          expect(q, `${city} ${issue}: a question page across a cut`).toBeUndefined();
          continue;
        }
        if (!q) continue;
        const word = /<span class="qa__word"[^>]*>([^<]*)</.exec(await (await request.get(q)).text())?.[1];
        expect(word, `${city} ${issue}: a direction across a break`).toMatch(/^(Not clearly|Mixed)\.$/);
      }
    }
    expect(checked).toBeGreaterThan(30);
  });

  test('a change in measurement over a range of months is read as a range', async ({ page }) => {
    // London's Labour Force Survey problems are marked from January 2023 to December 2024; the
    // year before the latest reads October to December 2024.
    await page.goto('/london/is-unemployment-going-up/');
    expect(await text(page, '.qa')).toMatch(/^Not clearly\. .*from January 2023 to December 2024, inside the months compared/);
  });

  test('the line stops at a cut, and the issue page lists each break with what changed', async ({ page }) => {
    await page.goto('/munich/safety/');
    const d = await page.locator('.ihead__line path.voice--official').first().getAttribute('d');
    expect((d ?? '').match(/M/g)?.length ?? 0).toBeGreaterThanOrEqual(2);
    await expect(page.locator('.ihead__line .brk--cut')).toHaveCount(1);
    expect(await text(page, '.brk-list')).toMatch(/2024: .*statistical yearbook/);
  });

  test('on the chart a break is ruled on the official panel only, a range at both ends, and no average spans a cut', async ({ page }) => {
    // New York's air: the source marks a change of method from January to December 2025 (rescore 4).
    test.skip(!voiceShown('new-york', 'official').includes('environment'), 'New York’s air is not shown in this month’s data');
    await page.goto('/new-york/environment/');
    const plot = page.locator('.chart__plot').first();
    const marks = plot.locator('.brk');
    await expect(marks).toHaveCount(2);
    const first = plot.locator('.panel').first();
    expect(await first.locator('.brk').count()).toBe(2);
    const m = await plot.evaluate((el) => {
      const t0 = Number(el.getAttribute('data-t0'));
      const t1 = Number(el.getAttribute('data-t1'));
      const svg = el.querySelector('.panel .panel__lines svg') as SVGSVGElement;
      const w = svg.viewBox.baseVal.width;
      const d = el.querySelectorAll('.panel')[0].querySelectorAll('path.voice--official:not(.voice--raw)')[0].getAttribute('d') ?? '';
      const starts = [...d.matchAll(/M\s*([\d.]+)/g)].map((x) => (Number(x[1]) / w) * 100);
      const brk = parseFloat((el.querySelector('.brk') as HTMLElement).style.left);
      return { starts, brk, month: 100 / (t1 - t0) };
    });
    expect(m.starts.length).toBeGreaterThanOrEqual(2);
    const after = m.starts.find((x) => x > m.brk) ?? 0;
    // The first average after the cut is the one whose twelve months all sit after it.
    expect(after - m.brk).toBeGreaterThanOrEqual(10.5 * m.month);
  });

  test("a publisher's flagged break is said beside the answer", async ({ page }) => {
    await page.goto('/munich/is-unemployment-going-up/');
    expect(await text(page, '.qa')).toMatch(/^Not clearly\. .* against .*The publisher marks a break in this series/);
  });
});

test.describe('do the voices move together', () => {
  test('the issue page gives each published pair its reading and figures', async ({ page }) => {
    // The pairs that pass their checks in the month's data, in the page's order, each under the
    // words of its own reading. Not skipped where none passes: then the page gives no reading
    // at all, and that is checked too.
    const shown = pairsShown('new-york', 'economy');
    const stored = (v: string) => ALIGN.cities['new-york'].economy[v]!;
    await page.goto('/new-york/economy/');
    const pairs = page.locator('.pair');
    await expect(pairs).toHaveCount(shown.length);
    const heads = (await page.locator('.pair .pair__h').allTextContents()).map((t) => t.replace(/\s+/g, ' ').trim());
    expect(heads).toEqual(shown.map((v) => `${PAIR_WORDS[v]}: ${BAND_WORDS[stored(v).band!]}`));
    if (!shown.length) return;
    const all = (await pairs.allTextContents()).join(' ');
    expect(all).toMatch(/Correlation \d\.\d\d, likely between -?\d\.\d\d and -?\d\.\d\d/);
    // Where a gap was looked for and none confirmed, the page says that this is not agreement.
    const looked = shown.some((v) => stored(v).gap_test?.tested && !stored(v).gap_test?.flagged);
    if (looked) expect(all).toMatch(/None could be confirmed, which does not mean they agree/);
    else expect(all).not.toMatch(/None could be confirmed/);
  });

  test('on a desktop the readings sit below the chart on every issue page that has them', async ({ page }) => {
    const pages = ['/new-york/', '/hong-kong/'].flatMap((c) => ['safety', 'economy', 'housing', 'transport', 'environment', 'health', 'cost_of_living', 'governance'].map((i) => `${c}${i}/`));
    for (const size of [{ width: 1100, height: 600 }, { width: 1440, height: 900 }, { width: 1920, height: 1080 }]) {
      await page.setViewportSize(size);
      for (const path of pages) {
        const res = await page.goto(path);
        if (res?.status() !== 200 || (await page.locator('.pairs').count()) === 0) continue;
        const [chart, list] = await Promise.all([page.locator('section[aria-labelledby="score-h"] [data-score]').boundingBox(), page.locator('.pairs').boundingBox()]);
        expect(list!.y, `${path} at ${size.width}`).toBeGreaterThanOrEqual(chart!.y + chart!.height);
      }
    }
  });

  test('a reading too uncertain to give says why, and a search reading says it rests on one form', async ({ page }) => {
    // Which readings are too uncertain, and why, moves when a month's search downloads come
    // in (New York's and Hong Kong's are pulled monthly since 2026-12-30), so the pages are
    // found in the data and not named here. New York first, where it has them.
    type Pair = { published: boolean; band: string | null; band_reason: string | null; r: number | null; single_form: boolean | null };
    const a = JSON.parse(readFileSync(new URL('../../data/alignment.json', import.meta.url), 'utf8'));
    const all = Object.entries(a.cities as Record<string, Record<string, Record<string, Pair>>>)
      .sort(([x], [y]) => Number(y === 'new-york') - Number(x === 'new-york'))
      .flatMap(([city, issues]) => Object.entries(issues).flatMap(([issue, pairs]) => Object.entries(pairs).map(([kind, p]) => ({ city, issue, kind, p }))))
      .filter((x) => x.p.published && x.p.band && x.p.r !== null);
    const said = async (x: { city: string; issue: string }) => (await page.goto(`/${x.city}/${x.issue}/`))?.status() === 200 ? (await page.locator('.pair').allTextContents()).join(' ') : '';
    let unclear = 0;
    for (const x of all.filter((x) => x.p.band === 'unclear' && x.p.band_reason).slice(0, 3)) {
      const text = await said(x);
      if (!text) continue;
      unclear++;
      expect(text, `${x.city} ${x.issue} ${x.kind}`).toMatch(/Too uncertain/);
      expect(text, `${x.city} ${x.issue} ${x.kind}`).toContain(x.p.band_reason!);
    }
    expect(unclear).toBeGreaterThan(0);
    let single = 0;
    for (const x of all.filter((x) => x.kind === 'search' && x.p.single_form && x.p.band !== 'unclear').slice(0, 3)) {
      const text = await said(x);
      if (!text) continue;
      single++;
      expect(text, `${x.city} ${x.issue}`).toMatch(/comes from the share of tracked searches alone/);
    }
    expect(single).toBeGreaterThan(0);
  });

  test('every reading set against an official figure says whether a gap was looked for', async ({ request }) => {
    // /alignment/ says the issue pages say it (rescore 5): walk every published reading in the data.
    const a = JSON.parse(readFileSync(new URL('../../data/alignment.json', import.meta.url), 'utf8'));
    let n = 0;
    for (const [city, issues] of Object.entries(a.cities) as [string, Record<string, Record<string, { published: boolean; band: string | null; r: number | null }>>][]) {
      for (const [issue, pairs] of Object.entries(issues)) {
        const shown = Object.entries(pairs).filter(([k, p]) => k !== 'news_search' && p.published && p.band && p.r !== null);
        if (!shown.length) continue;
        // Issue pages keep the issue id as their slug (/new-york/cost_of_living/).
        const res = await request.get(`/${city}/${issue}/`);
        if (res.status() !== 200) continue;
        const html = await res.text();
        const lis = [...html.matchAll(/<li class="pair"[^>]*>(.*?)<\/li>/gs)].map((m) => m[1].replace(/<[^>]+>/g, ''));
        for (const li of lis.filter((x) => !/^\s*News and searches/.test(x))) {
          n++;
          expect(li, `${city} ${issue}`).toMatch(/was looked for/);
        }
      }
    }
    expect(n).toBeGreaterThanOrEqual(10);
  });

  test('Methods in full counts the search readings that have had the second-form check', async ({ page }) => {
    const a = JSON.parse(readFileSync(new URL('../../data/alignment.json', import.meta.url), 'utf8'));
    const search = Object.values(a.cities as Record<string, Record<string, Record<string, { published: boolean; band: string | null; r: number | null; single_form?: boolean }>>>)
      .flatMap((issues) => Object.values(issues).map((p) => p.search))
      .filter((p) => p && p.published && p.band && p.r !== null);
    await page.goto('/methods/technical/');
    const said = await text(page, '[data-search-checked]');
    if (search.every((p) => p.single_form)) expect(said).toBe('Today no search reading has had that check.');
    else expect(said).not.toMatch(/no search reading/);
  });

  test('the city page says how attention followed the official figures across its issues', async ({ page }) => {
    await page.goto('/new-york/');
    // No gap confirmed: the shaded band is not explained, since none is drawn. True whichever
    // voices the month shows.
    expect(await text(page, 'main')).not.toMatch(/A shaded band marks/);
    // Said only while the city-wide reading passes (it needs three published pairs of one voice).
    const wide = ALIGN.city_level['new-york']?.search;
    if (!wide?.published) {
      expect(await text(page, 'main')).not.toMatch(/On average across \d+ issues, searches in New York/);
      return;
    }
    // The number of issues and the reading are the data's ("tended to rise when the official
    // figures got worse" across seven issues on 2026-12-30): a month's search downloads can move both.
    expect(await text(page, 'main')).toContain(`On average across ${wide.n_pairs} issues, searches in New York ${CITY_WIDE_WORDS[wide.band!]}: average correlation`);
    // With no gap, the head leads with the issue the voices most clearly moved together on.
    expect(await text(page, '.cityhead')).toMatch(/These lines are economy/);
  });

  test('one page gives every reading, city by city, and nothing where a pair did not pass', async ({ page }) => {
    await page.goto('/alignment/');
    // A row for each issue with a reading that passes (eight on 2026-12-30; two on 3 February 2027
    // if New York's search is past its expected update and only news pairs are left).
    const nyIssues = ISSUE_IDS.filter((i) => pairsShown('new-york', i).length);
    await expect(page.locator('section#new-york .al-table tbody tr')).toHaveCount(nyIssues.length);
    // Every cell, from the data: a column for each kind of pair that passes on some issue, and
    // in it the words of that issue's reading, or "Not shown" where the pair did not pass there.
    // (Before, the table had only to say "Closely together" and "Not shown" somewhere, so a cell
    // that hid a reading, or gave one the data does not, passed.)
    const cols = PAIRINGS.filter((v) => nyIssues.some((i) => pairsShown('new-york', i).includes(v)));
    const heads = (await page.locator('section#new-york .al-table thead th').allTextContents()).map((t) => t.replace(/\s+/g, ' ').trim());
    expect(heads).toEqual(nyIssues.length ? ['Issue', ...cols.map((v) => PAIR_WORDS[v])] : []);
    const cells = await page.locator('section#new-york .al-table tbody tr').evaluateAll((rows) =>
      rows.map((tr) => ({
        issue: tr.querySelector('th a')!.getAttribute('href')!.split('/').slice(-3)[1],
        // A place among cities may follow the reading (", 2 of 5"): the reading is what is checked.
        says: [...tr.querySelectorAll('td')].map((td) => (td.textContent ?? '').replace(/\s+/g, ' ').trim().replace(/, \d+ of \d+$/, '')),
      })),
    );
    expect(cells).toEqual(nyIssues.map((i) => ({ issue: i, says: cols.map((v) => (pairsShown('new-york', i).includes(v) ? BAND_WORDS[ALIGN.cities['new-york'][i][v]!.band!] : 'Not shown')) })));
    await expect(page.locator('section#new-york a[href$="/new-york/economy/#score-h"]')).toHaveCount(nyIssues.includes('economy') ? 1 : 0);
    // The list of what was tested follows the data: a city whose news passes the gate and has official figures joins it.
    // So does a city's search: Hong Kong and New York have had it tested since their sets got requests of their own (staged 2026-12-15).
    expect(await text(page, 'main')).toMatch(/was looked for where both forms of the attention measure were there: news on six issues( and searches on [a-z -]+ issues)? in Hong Kong, news on six issues( and searches on [a-z -]+ issues)? in New York(,| and) news on four issues and searches on two issues in London((,| and) [^.]+)?\. None could be confirmed\. [A-Z][a-z -]+ of the [a-z -]+ readings on this page that set attention against an official figure were among those tested; for the rest no gap was looked for, which each one.s issue page says/);
    await expect(page.locator('section#london')).toHaveCount(0);
  });
});

test.describe('getting around', () => {
  test('without script on a phone the header keeps its links on one line and the page its width', async ({ browser, baseURL }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    const ctx = await browser.newContext({ viewport: { width: 390, height: 660 }, javaScriptEnabled: false, isMobile: true, hasTouch: true });
    const p = await ctx.newPage();
    await p.goto(`${baseURL}/new-york/`);
    const r = await p.evaluate(() => ({ wide: document.documentElement.scrollWidth - innerWidth, tall: Math.max(...[...document.querySelectorAll('.mast__nav a')].map((a) => a.getBoundingClientRect().height)) }));
    expect(r.wide).toBeLessThanOrEqual(0);
    expect(r.tall).toBeLessThan(60);
    await ctx.close();
  });

  test('Rankings and Find are in the header, and the site links come before the city index', async ({ page }) => {
    await page.goto(QUESTION_PAGES[0]);
    await expect(page.locator('#mast-nav a[href$="/rankings/"]')).toHaveCount(1);
    await expect(page.locator('#mast-nav a[href$="/find/"]')).toHaveCount(1);
    const order = await page.evaluate(() => {
      const site = document.querySelector('.foot__site');
      const cities = document.querySelector('#cities');
      return site && cities ? site.compareDocumentPosition(cities) & Node.DOCUMENT_POSITION_FOLLOWING : 0;
    });
    expect(order).toBeTruthy();
  });

  test('Status fits a phone, its city names stay while the grid pans, and the long list is folded', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone width');
    await page.goto('/status/');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const name = page.locator('.st-table tbody th').first();
    const before = (await name.boundingBox())!.x;
    await page.locator('.st-scroll').evaluate((el) => (el.scrollLeft = 200));
    expect(Math.abs((await name.boundingBox())!.x - before)).toBeLessThan(1);
    await expect(page.locator('.st-fold')).not.toHaveAttribute('open');
    // The fold says what is inside, and the grid can be panned from the keyboard.
    expect(await page.locator('.st-fold__s').innerText()).toMatch(/^Show all \d+ late series/);
    await page.locator('.st-fold__s').click();
    expect(await page.locator('.st-fold__s').innerText()).toMatch(/^Hide the \d+ late series/);
    await expect(page.locator('.st-scroll')).toHaveAttribute('tabindex', '0');
  });

  test('the three voices open only the pages about them; Status and Rankings open on their own', async ({ page }) => {
    for (const path of ['/about/', '/limits/', '/methods/technical/']) {
      await page.goto(path);
      await expect(page.locator('.pg-head .pg-lines[role="img"]'), path).toHaveCount(1);
    }
    for (const path of ['/status/', '/rankings/', '/find/']) {
      await page.goto(path);
      await expect(page.locator('.pg-head .strip'), path).toHaveCount(0);
    }
    await page.goto('/rankings/');
    expect(await page.locator('.pg-head .rk-peek__row').count()).toBeGreaterThanOrEqual(3);
  });
});

// The tests above follow the month's data: which city stands for the official-only cities, which
// pages have news or search, which pairs pass. A test that follows the data checks less when the
// data shows less, and passes when there is nothing left for it to check. So these hold every
// page to the data the other way round, with no city chosen: once the gates are frozen a city
// has a page exactly when the data shows one of its voices, a page draws a voice's line exactly
// where the data shows that voice on that issue, the page of readings gives each city's pairs as
// the data has them, a city-wide reading is given exactly where the data has one, and the
// rankings name every city measured their way whose figure the data shows and no other. A line drawn for a
// voice the data hides (a search file past its expected update, still drawn beside an official
// line) fails here, and so does a shown voice with no line. Read from the built files, so they
// cost no browser. They hold no count of pages or cities: a month that hides series has fewer.
test.describe('what is drawn is what the data shows', () => {
  const dist = new URL('../dist/', import.meta.url);
  const WHY = 'in preview a voice still waiting on its checks is drawn too, so the lines are not the published ones';
  // Written and tried on frozen data only: there is no preview data left to try them on.
  const WHY_PREVIEW = 'written for the frozen gates; not tried on preview data';
  const page_ = (path: string): string | undefined => {
    try {
      return readFileSync(new URL(`${path.slice(1)}index.html`, dist), 'utf8');
    } catch {
      return undefined;
    }
  };
  /** The voices the data shows on one issue of a city, in the pages' order. */
  const shown = (c: (typeof CITIES)[number], issue: string): string[] => VOICES.filter((v) => (c.voices[v].issues_published ?? []).includes(issue));

  test('a city has a page exactly when the data shows one of its voices', () => {
    test.skip(!FROZEN, 'in preview every city has a page');
    for (const c of CITIES) expect(page_(`/${c.id}/`) !== undefined, `/${c.id}/`).toBe(listed(c));
  });

  test('every city page draws, on each stave, the lines of the voices the data shows on that issue, and no other stave', () => {
    test.skip(!FROZEN, WHY);
    let pages = 0;
    for (const c of CITIES.filter(listed)) {
      // A page that is not there draws nothing, and fails below under its own name.
      const html = page_(`/${c.id}/`) ?? '';
      // Each stave of the open score, with the lines of its large drawing.
      const parts = html.split(/<div class="stave"[^>]*\bdata-stave="([a-z_]+)"/);
      const drawn: [string, string[]][] = [];
      for (let k = 1; k < parts.length; k += 2) {
        const open = /data-open-voices[^>]*>(.*?)<\/svg>/s.exec(parts[k + 1])?.[1] ?? '';
        const lines = new Set([...open.matchAll(/data-voice="(\w+)"/g)].map((m) => m[1]));
        drawn.push([parts[k], VOICES.filter((v) => lines.has(v))]);
      }
      const want = ISSUE_IDS.map((i): [string, string[]] => [i, shown(c, i)]).filter(([, v]) => v.length > 0);
      expect(drawn, `/${c.id}/`).toEqual(want);
      expect(drawn.length, `/${c.id}/ has a page, so it draws a stave`).toBeGreaterThan(0);
      pages++;
    }
    expect(pages).toBeGreaterThan(0);
    expect(pages).toBe(CITY_COUNT);
  });

  test('every issue page draws the lines of the voices the data shows on it, and no other', () => {
    test.skip(!FROZEN, WHY);
    let pages = 0;
    for (const c of CITIES.filter(listed)) {
      let withLines = 0;
      for (const i of ISSUE_IDS) {
        const html = page_(`/${c.id}/${i}/`);
        expect(html !== undefined, `/${c.id}/${i}/ is built`).toBe(true);
        const lines = new Set([...(html ?? '').matchAll(/class="voice voice--(official|news|search)\b/g)].map((m) => m[1]));
        const want = shown(c, i);
        expect(VOICES.filter((v) => lines.has(v)), `/${c.id}/${i}/`).toEqual(want);
        pages++;
        withLines += lines.size > 0 ? 1 : 0;
      }
      // Not an empty pass: a city has a page because one of its voices is shown, so one of its
      // issue pages draws a line (694 of 1,251 issue pages do on 2026-12-30). No count is written
      // here: a month that hides series lowers it, and this suite runs on that month's data.
      expect(withLines, `/${c.id}/ has a page, so one of its issue pages draws a line`).toBeGreaterThan(0);
    }
    expect(pages).toBeGreaterThan(0);
    expect(pages).toBe(CITY_COUNT * ISSUE_IDS.length);
  });

  test('the page of readings gives every city’s pairs as the data has them: its rows, its columns and each cell', () => {
    // Not only New York's table (the test under "do the voices move together" reads its words):
    // a cell filled or emptied in any city's table is a reading the data does not give.
    test.skip(!FROZEN, WHY_PREVIEW);
    const html = page_('/alignment/') ?? '';
    const onPage: Record<string, { cols: string[]; rows: [string, ...string[]][] }> = {};
    for (const m of html.matchAll(/<section class="pg-block"[^>]*\bid="([a-z][a-z0-9-]*)"[^>]*>(.*?)<\/section>/gs)) {
      const [head, body] = (/<thead[^>]*>(.*?)<\/thead>\s*<tbody[^>]*>(.*?)<\/tbody>/s.exec(m[2]) ?? ['', '', '']).slice(1);
      const cols = [...head.matchAll(/<th\b[^>]*>(.*?)<\/th>/gs)].map((th) => th[1].replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim());
      const rows = [...body.matchAll(/<tr\b[^>]*>(.*?)<\/tr>/gs)].map((tr): [string, ...string[]] => [
        new RegExp(`/${m[1]}/([a-z_]+)/#score-h"`).exec(tr[1])?.[1] ?? '',
        ...[...tr[1].matchAll(/<td\b[^>]*>\s*<span class="al-(?:band al-band--([a-z]+)|none)"/g)].map((td) => td[1] ?? 'none'),
      ]);
      onPage[m[1]] = { cols, rows };
    }
    const inData: typeof onPage = {};
    for (const c of CITIES.filter(listed)) {
      const issues = ISSUE_IDS.filter((i) => pairsShown(c.id, i).length);
      if (!issues.length) continue;
      const kinds = PAIRINGS.filter((v) => issues.some((i) => pairsShown(c.id, i).includes(v)));
      inData[c.id] = { cols: ['Issue', ...kinds.map((v) => PAIR_WORDS[v])], rows: issues.map((i) => [i, ...kinds.map((v) => (pairsShown(c.id, i).includes(v) ? ALIGN.cities[c.id][i][v]!.band! : 'none'))]) };
    }
    expect(onPage).toEqual(inData);
  });

  test('a city-wide reading is given exactly where the data has one, on the city’s page and on the page of readings, in the words of its reading', () => {
    test.skip(!FROZEN, WHY_PREVIEW);
    // Each one is found by the number of issues it counts, which is traced to its place in the
    // data, and read as: city, voice, number of issues, reading.
    const given = (html: string): string[] =>
      [...html.matchAll(/data-trace="alignment\.json#\/city_level\/([a-z][a-z0-9-]*)\/(news|search)\/n_pairs"[^>]*>(\d+)<\/data> issues, (.*?): average correlation/gs)].map((m) => {
        const words = m[4].replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
        const reading = Object.keys(CITY_WIDE_WORDS).find((b) => words.startsWith(m[2] === 'news' ? 'local news in ' : 'searches in ') && words.endsWith(` ${CITY_WIDE_WORDS[b]}`));
        return `${m[1]} ${m[2]} ${m[3]} ${reading ?? words}`;
      });
    const inData = (c: (typeof CITIES)[number]): string[] =>
      (['news', 'search'] as const).flatMap((v) => {
        const x = ALIGN.city_level[c.id]?.[v];
        return x?.published && x.band ? [`${c.id} ${v} ${x.n_pairs} ${x.band}`] : [];
      });
    for (const c of CITIES.filter(listed)) expect(given(page_(`/${c.id}/`) ?? ''), `/${c.id}/`).toEqual(inData(c));
    expect(given(page_('/alignment/') ?? '').sort()).toEqual(CITIES.filter(listed).flatMap(inData).sort());
  });

  test('the rankings name every city measured their way whose figure the data shows, and no city whose figure it hides', () => {
    test.skip(!FROZEN, WHY_PREVIEW);
    type Stored = { source: { publisher: string }; indicator: { short_title: string; unit: string; frequency: string; worse_when?: string }; area: { scope?: string }; components: unknown[] };
    const stored = (city: string, issue: string): Stored | undefined => {
      try {
        return JSON.parse(readFileSync(new URL(`../../data/official/${city}/${issue}.json`, import.meta.url), 'utf8'));
      } catch {
        return undefined;
      }
    };
    // What makes two cities' figures one ranking (src/lib/rankings.ts): one publisher, one
    // measure, one unit, how often it comes, a level or a change, and one kind of area.
    const measured = (f: Stored): string => [f.source.publisher, f.indicator.short_title, f.indicator.unit, f.indicator.frequency, f.indicator.worse_when === 'faster' ? 'yoy' : 'level', f.area.scope ?? 'city'].join('|');
    const shownOn = new Map(CITIES.filter(listed).map((c) => [c.id, officialShown(c)]));
    // Each row of a ranking, and each city listed under it as measured the same way with no
    // figure for the period, names its cities with a link to the issue page the figure is on.
    const named = new Set<string>();
    for (const d of readdirSync(new URL('rankings/', dist), { withFileTypes: true }).filter((x) => x.isDirectory())) {
      const html = page_(`/rankings/${d.name}/`) ?? '';
      let rows = 0;
      for (const row of html.matchAll(/<li\b[^>]*\bclass="rank__(?:row|miss)\b[^>]*>(.*?)<\/li>/gs)) {
        const who = [...row[1].matchAll(/href="[^"]*\/([a-z][a-z0-9-]*)\/([a-z_]+)\/"/g)];
        expect(who.length, `/rankings/${d.name}/ names the cities of each row`).toBeGreaterThan(0);
        for (const [, city, issue] of who) {
          expect(shownOn.get(city) ?? [], `/rankings/${d.name}/ names ${city} for ${issue}`).toContain(issue);
          named.add(`${city}/${issue}`);
        }
        rows++;
      }
      // A ranking is three areas or more, so its page has rows to read.
      expect(rows, `/rankings/${d.name}/`).toBeGreaterThan(0);
    }
    // Every measure that is ranked somewhere, and every city the data shows a figure of that
    // measure for: each is named in a ranking. A city dropped from the lists while its figure
    // is shown fails here. (A place that is part of another city, a borough, is in no ranking.)
    const ranked = new Set([...named].map((k) => stored(...(k.split('/') as [string, string]))).flatMap((f) => (f ? [measured(f)] : [])));
    const due: string[] = [];
    for (const c of CITIES.filter(listed)) {
      if (partOf[c.id]) continue;
      for (const i of officialShown(c)) {
        const f = stored(c.id, i);
        if (f && f.components.length === 1 && ranked.has(measured(f))) due.push(`${c.id}/${i}`);
      }
    }
    expect([...named].sort()).toEqual(due.sort());
  });
});

test.describe('what each voice can tell you, and where the lines parted', () => {
  // Cayden, 2026-12-09: the site informs and educates; it makes no claim. Every issue page says
  // what each voice it draws can and can't tell you, written for that issue and that measure.
  // Where the drawn lines part for a stretch, the page may say so in plain words with dates,
  // always with the note that a split like this can happen by chance, and never "confirmed"
  // unless the formal gap test confirmed it.
  const dist = new URL('../dist/', import.meta.url);
  // Issue pages keep the issue id as their slug, underscore included (/new-york/cost_of_living/).
  const issueIds: string[] = JSON.parse(readFileSync(new URL('../../data/methods.json', import.meta.url), 'utf8')).issues.map((i: { id: string }) => i.id);
  const text = (html: string) => html.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
  const issuePages = (): { path: string; html: string }[] =>
    readdirSync(dist, { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .flatMap((d) =>
        issueIds.flatMap((i) => {
          try {
            return [{ path: `/${d.name}/${i}/`, html: readFileSync(new URL(`${d.name}/${i}/index.html`, dist), 'utf8') }];
          } catch {
            return [];
          }
        }),
      );

  test('every issue page with a figure explains each voice it draws', () => {
    const pages = issuePages();
    expect(pages.length).toBeGreaterThan(300);
    for (const { path, html } of pages) {
      const hasChart = html.includes('id="chart-h"');
      expect(html.includes('data-voice-notes'), path).toBe(hasChart);
      if (!hasChart) continue;
      const voices = [...html.matchAll(/data-voice-note="(\w+)"/g)].map((m) => m[1]);
      const drawn = ['news', 'search'].filter((v) => html.includes(`class="voice voice--${v}`) || html.includes(`stave__line--${v}`));
      for (const v of drawn) expect(voices, `${path} ${v}`).toContain(v);
      for (const m of html.matchAll(/data-voice-note="\w+"[^>]*>(.*?)<\/div>/gs)) {
        const t = text(m[1]);
        expect(t, path).toMatch(/It can tell you\. \S/);
        expect(t, path).toMatch(/It can’t tell you\. \S/);
      }
    }
  });

  test('the notes are written for the issue and the measure, not the same lines everywhere', async ({ page }) => {
    const seen: Record<string, Set<string>> = { official: new Set(), news: new Set(), search: new Set() };
    const noted: Record<string, string[]> = { official: [], news: [], search: [] };
    for (const issue of issueIds.filter((i) => i !== 'governance')) {
      await page.goto(`/new-york/${issue}/`);
      for (const v of ['official', 'news', 'search']) {
        const note = page.locator(`[data-voice-note="${v}"] p`).first();
        if (!(await note.count())) continue;
        noted[v].push(issue);
        seen[v].add(await note.innerText());
      }
    }
    const withOfficial = noted.official.length;
    // A voice's note is on the pages of the issues the month's data shows that voice on, and on
    // no other: a note for a voice the data hides fails here, and so does a shown voice left
    // without its note. (A floor alone passes at nought: "at least none" is always true.)
    const shownOn = (v: 'official' | 'news' | 'search') => issueIds.filter((i) => i !== 'governance' && voiceShown('new-york', v).includes(i));
    for (const v of VOICES) expect(noted[v], `New York’s ${v} notes`).toEqual(shownOn(v));
    // Each voice's first line differs from one issue to the next.
    // As many as the month's data draws, up to the counts on 2026-12-30.
    const drawn = (v: 'official' | 'news' | 'search') => shownOn(v).length;
    expect(withOfficial).toBeGreaterThanOrEqual(Math.min(6, drawn('official')));
    expect(seen.official.size).toBe(withOfficial);
    expect(seen.search.size).toBeGreaterThanOrEqual(Math.min(3, drawn('search')));
    expect(seen.news.size).toBeGreaterThanOrEqual(Math.min(2, drawn('news')));
    await page.goto('/new-york/safety/');
    const official = await page.locator('[data-voice-note="official"]').innerText();
    // What gets counted, that a city figure hides its neighbourhoods, and how late it comes.
    expect(official).toMatch(/never reported|nobody reports/);
    expect(official).toMatch(/neighbourhoods/);
    // A yearly figure for an area wider than the city that comes out more than a month late, the
    // first on the pages (Amsterdam's environment was the example; once the gates are frozen it is
    // hidden, and Paris's economy is one such figure that stays).
    const wide = CITIES.filter(listed).flatMap((c) => officialShown(c).map((i) => `/${c.id}/${i}/`)).find((p) => {
      const [, c, i] = p.split('/');
      const o = officialFile(c, i);
      return o?.area.scope === 'wider' && o.indicator.frequency === 'A' && (o.release_lag_months ?? 0) >= 1.5;
    });
    expect(wide, 'a yearly figure for a wider area is on the pages').toBeTruthy();
    await page.goto(wide!);
    const ams = await page.locator('[data-voice-note="official"]').innerText();
    expect(ams).toMatch(/wider than the city/);
    expect(ams).toMatch(/comes out about \d+ months after the year it covers/);
  });

  test('a stretch where the lines parted is said with its dates, and always with the chance note', () => {
    let n = 0;
    for (const { path, html } of issuePages()) {
      const sec = /<section[^>]*data-observations[^>]*>(.*?)<\/section>/s.exec(html);
      const all = text(html);
      // Never a claim, on any issue page.
      expect(all, path).not.toMatch(/gap the site found|proof that|got it right|news was wrong/i);
      if (!sec) continue;
      const items = [...sec[1].matchAll(/<li class="parted__item"([^>]*)>(.*?)<\/li>/gs)];
      expect(items.length, path).toBeGreaterThan(0);
      for (const [, attrs, body] of items) {
        n++;
        const t = text(body);
        // Each line against its own value a year earlier, which is what the data holds: "rose"
        // would read as movement within the months, which a drawn line need not show.
        expect(t, path).toMatch(/^(In \d{4}|From [A-Z][a-z]+( \d{4})? to [A-Z][a-z]+ \d{4}), (news coverage of|searches about) .+ ran (higher|lower) than a year earlier, while .+ ran (higher|lower|faster|slower)(, which is (better|worse))?\.( Confirmed by the formal gap test\.)?$/);
        expect(/Confirmed/.test(t), path).toBe(attrs.includes('data-confirmed'));
      }
      const chance = /data-chance[^>]*>(.*?)<\/p>/s.exec(sec[1]);
      expect(chance, path).not.toBeNull();
      expect(text(chance![1]), path).toMatch(/^Over this much history, (a split like this|splits like these) can happen by chance/);
      expect(text(chance![1]), path).toMatch(/formal gap test/);
    }
    expect(n).toBeGreaterThanOrEqual(3);
  });

  test('a measure where lower is worse says which way is better', async ({ page }) => {
    await page.goto('/new-york/transport/');
    await expect(page.locator('[data-observations] li').first()).toContainText('on-time performance ran higher, which is better');
    await page.goto('/new-york/economy/');
    await expect(page.locator('[data-observations] li').first()).toContainText('From April to November 2023, news coverage of the economy ran higher than a year earlier, while the unemployment rate ran lower.');
  });

  test('a short title shared by two measures gets the note for its own measure', async ({ page }) => {
    // "Private rent index" is Hong Kong's RVD index and London's ONS index. Each keeps its own
    // note, whatever the month's data shows.
    expect(officialNotesById.hk_housing_main!.cant).toContain('Subdivided flats');
    expect(officialNotesById.london_housing_main!.cant).toContain('new lets');
    expect(officialNotesById.london_housing_main!.cant).not.toContain('Subdivided');
    // On the page a note stands beside a figure that is shown. A figure the data hides (past its
    // expected update at a monthly refresh, as London's rents are on 3 January 2027) has none.
    const shown = (city: string) => officialShown(CITIES.find((c) => c.id === city)!).includes('housing');
    await page.goto('/hong-kong/housing/');
    const hongKong = page.locator('[data-voice-note="official"]');
    if (shown('hong-kong')) await expect(hongKong).toContainText('Subdivided flats');
    else await expect(hongKong).toHaveCount(0);
    await page.goto('/london/housing/');
    const london = page.locator('[data-voice-note="official"]');
    if (shown('london')) {
      await expect(london).toContainText('new lets');
      await expect(london).not.toContainText('Subdivided');
    } else await expect(london).toHaveCount(0);
  });

  test('every stretch in the data whose lines are both drawn is on its page', async ({ request }) => {
    const raw = (c: string) => JSON.parse(readFileSync(new URL(`../../data/gaps/${c}.json`, import.meta.url), 'utf8'));
    for (const city of ['new-york', 'hong-kong']) {
      const obs = raw(city).observations as { issue: string; voice: string; end: string }[];
      for (const issue of new Set(obs.map((o) => o.issue))) {
        const res = await request.get(`/${city}/${issue}/`);
        expect(res.status(), `${city} ${issue}`).toBe(200);
        const html = await res.text();
        const listed = [...html.matchAll(/<li class="parted__item"/g)].length;
        const drawn = obs.filter((o) => o.issue === issue && o.end >= '2015-01' && html.includes(`data-voice-note="${o.voice}"`) && html.includes('data-voice-note="official"'));
        expect(listed, `${city} ${issue}`).toBe(drawn.length);
      }
    }
  });
});

test.describe('an address that is not on the site', () => {
  test('gets the site\u2019s own page, with a way on, and stays out of search engines and the sitemap', async ({ page, request }) => {
    const res = await page.goto('/no-such-city/no-such-page/');
    expect(res?.status()).toBe(404);
    await expect(page.locator('h1')).toHaveText('There is no page at this address');
    // The links work from any depth: the page is served for every address the site lacks.
    await expect(page.locator('.pg-lede a[href="/find/"]')).toBeVisible();
    await expect(page.locator('.pg-lede a[href="/"]')).toBeVisible();
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex');
    await expect(page.locator('link[rel="canonical"]')).toHaveCount(0);
    expect(await (await request.get('/sitemap.xml')).text()).not.toContain('404');
    await page.locator('.pg-lede a[href="/find/"]').click();
    await page.waitForURL('**/find/');
  });

  test('every page names the tab\u2019s icon, and the files are there', async ({ page, request }) => {
    await page.goto('/about/');
    for (const sel of ['link[rel="icon"][type="image/svg+xml"]', 'link[rel="icon"][type="image/png"]', 'link[rel="apple-touch-icon"]']) {
      const href = await page.locator(sel).getAttribute('href');
      expect((await request.get(href ?? '/missing')).status(), sel).toBe(200);
    }
  });
});

test.describe('sitemap and share pictures', () => {
  test('the sitemap lists the new pages and every page names a share picture', async ({ page, request }) => {
    const map = await (await request.get('/sitemap.xml')).text();
    for (const path of [...QUESTION_PAGES, ...RANKING_PAGES, ...SITE_PAGES]) expect(map, path).toContain(`${path}</loc>`);
    for (const path of [QUESTION_PAGES[0], RANKING_PAGES[1], '/methods/']) {
      await page.goto(path);
      await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', /^https?:\/\/.+\/share\/.+\.png$/);
    }
  });

  test('a picture says what its page says', async ({ page, request }) => {
    const cards: { name: string; title: string; sub?: string; earth?: boolean; lines: unknown[] }[] = await (await request.get('/share/cards.json')).json();
    const card = (name: string) => cards.find((c) => c.name === name)!;
    expect(card('site').earth).toBe(true);
    // A question's picture carries its answer word over its question.
    await page.goto(QUESTION_PAGES[0]);
    const q = card(QUESTION_PAGES[0].replace(/^\/([^/]+)\/([^/]+)\/$/, '$1--$2'));
    expect(q.title).toBe(await text(page, '.qa__word'));
    expect(q.sub).toBe(await text(page, 'h1'));
    // A ranking's picture carries the page's own title.
    await page.goto(RANKING_PAGES[1]);
    expect(card('rankings--median-rent').title).toBe(await text(page, 'h1'));
    // No picture holds a digit.
    for (const c of cards) expect(`${c.title} ${c.sub ?? ''}`, c.name).not.toMatch(/\d/);
  });
});

test.describe('count words', () => {
  // Second break pass on PR 67 (2026-12-13), from the design reviewer's launch rescore: two murder
  // question pages said "it was 1 deaths". A count of exactly 1 takes the singular unit on every page.
  const PLURAL = 'deaths|offenses|offences|accidents|casualties|complaints|crimes|days|households|incidents|notifications|people|weeks|years';
  const ONE = new RegExp(`(?<![\\d.,])1 (${PLURAL})\\b`);
  const pages = (dir: URL): URL[] =>
    readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
      d.isDirectory() ? pages(new URL(`${d.name}/`, dir)) : d.name === 'index.html' ? [new URL(d.name, dir)] : [],
    );
  const visible = (html: string) =>
    html
      .replace(/<(script|style)[\s\S]*?<\/\1>/g, '')
      .replace(/<[^>]+>/g, '')
      .replace(/&nbsp;|&#160;/g, ' ')
      .replace(/\s+/g, ' ');

  test('a count of 1 takes the singular unit on every page', () => {
    const all = pages(new URL('../dist/', import.meta.url));
    expect(all.length).toBeGreaterThan(1000);
    const hits = all.flatMap((u) => {
      const m = visible(readFileSync(u, 'utf8')).match(new RegExp(`.{0,40}${ONE.source}.{0,20}`));
      return m ? [`${u.pathname.split('/dist/')[1]}: ${m[0]}`] : [];
    });
    expect(hits).toEqual([]);
  });
});
