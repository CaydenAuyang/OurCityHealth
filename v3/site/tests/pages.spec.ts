import { expect, test, type Page } from '@playwright/test';

// Checks on the built site (BRIEF.md section 6 and the art direction's limits): script budgets,
// keyboard paths, reduced motion, no script, and the things a reviewer found by running it.
const DOORS = ['/a/', '/b/', '/c/'];
const CITY_PAGES = ['/london/', '/new-york/', '/hong-kong/'];
const OFFICIAL_ONLY = ['/paris/'];
const ISSUE_PAGES = ['/london/safety/', '/new-york/economy/', '/hong-kong/housing/'];
const PAGES = [...DOORS, ...CITY_PAGES, ...OFFICIAL_ONLY, ...ISSUE_PAGES];

// Uncompressed bytes, which is stricter than the transfer size the budgets are written for.
const PAGE_BUDGET = 150 * 1024;
const DOOR_BUDGET = 300 * 1024;
const CITY_COUNT = 110;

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

const probe = (page: Page) => page.evaluate(() => window as unknown as Probe).then(({ __contexts, __painted, __glAt }) => ({ contexts: __contexts, painted: __painted, glAt: __glAt }));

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
      await expect(page.locator('.stave[data-reveal]:not(.is-in)')).toHaveCount(0);
      const longest = await page.evaluate(() => {
        const seconds = (v: string) => Math.max(...v.split(',').map((x) => (x.trim().endsWith('ms') ? parseFloat(x) / 1000 : parseFloat(x))));
        return Math.max(
          0,
          ...[...document.querySelectorAll('.stave__live, .stave__staff, .panel__lines, .strip__live, .rise > span, .find__say')].map((el) => {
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
    test('one graphic: nine staves on one time axis, no cards', async ({ page }) => {
      await page.goto(path);
      const score = page.locator('.score--open');
      await expect(score).toHaveCount(1);
      await expect(score.locator('.stave')).toHaveCount(9);
      await expect(page.locator('.card, [data-flip]')).toHaveCount(0);
      // Every stave's field starts and ends at the same x: one shared axis.
      const edges = await score.locator('.stave__field').evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; }));
      expect(new Set(edges.map((e) => e.join())).size).toBe(1);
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
        sessionStorage.setItem('och:from', JSON.stringify({ x: 0.5, y: 0.46 }));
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

    test('no card, and the way back does not sit on the wordmark', async ({ page }) => {
      await page.goto(path);
      await expect(page.locator('[data-flip], .flip, .card')).toHaveCount(0);
      const boxes = await page.evaluate(() => {
        const box = (s: string) => document.querySelector(s)!.getBoundingClientRect();
        const a = box('.crumbs');
        const b = box('.mast a');
        return { a: [a.left, a.top, a.right, a.bottom], b: [b.left, b.top, b.right, b.bottom] };
      });
      const apart = boxes.a[0] >= boxes.b[2] || boxes.a[2] <= boxes.b[0] || boxes.a[1] >= boxes.b[3] || boxes.a[3] <= boxes.b[1];
      expect(apart).toBe(true);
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
  });
}

// ---------------------------------------------------------------------------------------------
// Door A: Earth at night

test.describe('/a/ the globe', () => {
  test('the still shows first; WebGL starts after first paint', async ({ page }) => {
    await watchCanvas(page);
    await page.goto('/a/', { waitUntil: 'networkidle' });
    await expect(page.locator('.earth picture img, .earth img').first()).toBeVisible();
    const { painted, glAt } = await probe(page);
    if (glAt) expect(glAt).toBeGreaterThanOrEqual(painted);
  });

  test('search is in the headline, ready at once, and opens a city', async ({ page }) => {
    await page.goto('/a/');
    const input = page.locator('#earth-find');
    await expect(input).toBeVisible({ timeout: 1500 });
    await input.fill('lond');
    const first = page.locator('#earth-hits [role="option"]').first();
    await expect(first).toContainText('London');
    await page.keyboard.press('Enter');
    await page.waitForURL('**/london/', { timeout: 15000 });
    await expect(page.locator('h1')).toHaveText(/London/);
  });

  test('search answers for a place with no page', async ({ page }) => {
    await page.goto('/a/');
    const input = page.locator('#earth-find');
    await input.fill('lagos');
    const first = page.locator('#earth-hits [role="option"]').first();
    await expect(first).toContainText('Lagos');
    await expect(first).toContainText('No page yet. Nearest with one:');
  });

  test('keyboard: the globe takes focus, turns with the arrows and opens the tied city', async ({ page }) => {
    await page.goto('/a/', { waitUntil: 'networkidle' });
    const earth = page.locator('[data-earth]');
    await expect(earth).toHaveClass(/is-live/, { timeout: 20000 });
    await earth.focus();
    await page.keyboard.press('ArrowRight');
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 10000 });
    const href = await tag.getAttribute('href');
    expect(href).toMatch(/^\/[a-z-]+\/$/);
    await page.keyboard.press('Enter');
    await page.waitForURL(`**${href}`, { timeout: 15000 });
  });

  test('with WebGL off the still stays and search still works', async ({ page }) => {
    await watchCanvas(page, { noWebGL: true });
    await page.goto('/a/', { waitUntil: 'networkidle' });
    await expect(page.locator('.earth img').first()).toBeVisible();
    await page.locator('#earth-find').fill('hong');
    await expect(page.locator('#earth-hits [role="option"]').first()).toContainText('Hong Kong');
    await page.keyboard.press('Enter');
    await page.waitForURL('**/hong-kong/', { timeout: 15000 });
  });
});

// ---------------------------------------------------------------------------------------------
// Door B: one sentence

test.describe('/b/ the sentence', () => {
  test('each finding is one plain sentence drawn from the data', async ({ page }) => {
    await page.goto('/b/');
    const says = await page.locator('[data-find] .find__say').evaluateAll((els) => els.map((el) => (el.textContent ?? '').replace(/\s+/g, ' ').trim()));
    expect(says.length).toBe(6);
    for (const s of says) expect(s).toMatch(/^In [A-Z][A-Za-z ]+, the official figure on [a-z ]+ got (better|worse) for \d+ months while (news|searches) about it (rose|fell)\.$/);
    // Both directions are shown.
    expect(says.some((s) => s.includes('got better'))).toBe(true);
    expect(says.some((s) => s.includes('got worse'))).toBe(true);
  });

  test('it turns by itself, and can be paused and turned by hand', async ({ page }) => {
    await page.goto('/b/');
    const pause = page.locator('[data-finds-pause]');
    await expect(pause).toBeVisible();
    await pause.click();
    await expect(pause).toHaveAttribute('aria-pressed', 'true');
    const on = () => page.locator('[data-find].is-on').evaluate((el) => [...el.parentElement!.querySelectorAll('[data-find]')].indexOf(el));
    const before = await on();
    await page.locator('[data-find-go="2"]').click();
    await expect.poll(on).toBe(2);
    expect(before).not.toBe(2);
    await expect(page.locator('[data-find-go="2"]')).toHaveAttribute('aria-pressed', 'true');
  });

  test("the city's name is the search", async ({ page }) => {
    await page.goto('/b/');
    const input = page.locator('#finds-city');
    await expect(input).toBeVisible();
    // A city with a finding turns the sentence to it.
    await input.fill('lond');
    await expect(page.locator('#finds-hits [role="option"]').first()).toContainText('London');
    await page.keyboard.press('Enter');
    await expect(page.locator('[data-find].is-on')).toHaveAttribute('data-find-name', 'London');
    // Any other city opens its page.
    await input.fill('paris');
    await expect(page.locator('#finds-hits [role="option"]').first()).toContainText('Paris');
    await page.keyboard.press('Enter');
    await page.waitForURL('**/paris/', { timeout: 15000 });
  });

  test("the sentence hands over to the city's page", async ({ page }) => {
    await page.goto('/b/');
    const open = page.locator('[data-find].is-on [data-find-open]');
    const href = await open.getAttribute('href');
    await open.click();
    await page.waitForURL(`**${href}`, { timeout: 15000 });
    await expect(page.locator('.cityhead__name')).toBeVisible();
    // The arrival does not leave the page mid-transition.
    await expect(page.locator('html')).not.toHaveClass(/is-turning/, { timeout: 5000 });
  });
});

// ---------------------------------------------------------------------------------------------
// Door C: the score, playing

test.describe('/c/ the stage', () => {
  test('the score plays, and the key stops and starts it', async ({ page }) => {
    await page.goto('/c/', { waitUntil: 'networkidle' });
    const key = page.locator('[data-stage-play]');
    const month = page.locator('[data-stage-month]');
    await expect(key).toHaveAttribute('aria-label', 'Pause', { timeout: 10000 });
    const a = await month.textContent();
    await expect.poll(() => month.textContent(), { timeout: 8000 }).not.toBe(a);
    await key.click();
    await expect(key).toHaveAttribute('aria-label', 'Play');
    const held = await month.textContent();
    await page.waitForTimeout(700);
    expect(await month.textContent()).toBe(held);
    await key.click();
    await expect(key).toHaveAttribute('aria-label', 'Pause');
  });

  test('keyboard: a stave is read month by month and the city can be changed', async ({ page }) => {
    await page.goto('/c/', { waitUntil: 'networkidle' });
    const stave = page.locator('.score:not([hidden]) [data-stave]').first();
    await stave.focus();
    await page.keyboard.press('Home');
    const month = page.locator('[data-stage-month]');
    await expect(month).toHaveText('January 2015');
    await page.keyboard.press('ArrowRight');
    await expect(month).toHaveText('February 2015');
    // The year behind the staves is the playhead's year.
    await expect(page.locator('[data-stage-year]')).toHaveText('2015');
    await page.locator('[data-stage-city="london"]').click();
    await expect(page.locator('[data-stage-city="london"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('[data-stage-open="london"]')).toBeVisible();
    await expect(page.locator('.score[data-city="london"]')).toBeVisible();
  });

  test('the whole stage fits a 1280 by 720 window', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a laptop window');
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.goto('/c/', { waitUntil: 'networkidle' });
    await page.waitForTimeout(1500);
    const over = await page.evaluate(() =>
      [...document.querySelectorAll('.stage__band *')]
        .filter((el) => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && !el.closest('[hidden]') && !el.closest('.visually-hidden'))
        .map((el) => [el.className, Math.round(el.getBoundingClientRect().bottom)] as const)
        .filter(([, bottom]) => bottom > window.innerHeight + 1),
    );
    expect(over).toEqual([]);
  });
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

  test('the city index opens from the masthead, holds focus and gives it back', async ({ page }) => {
    await page.goto('/new-york/safety/');
    const opener = page.locator('.mast [data-cities-open], .mast a[href="#cities"]').first();
    await opener.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('#cities')).toBeVisible();
    expect(await page.locator('#cities a[href$="/"]').count()).toBeGreaterThanOrEqual(CITY_COUNT);
    await page.keyboard.press('Escape');
    await expect(opener).toBeFocused();
  });

  test('the sound switch is off until asked for', async ({ page }) => {
    await page.goto('/b/');
    const sound = page.locator('[data-sound]').first();
    await expect(sound).toBeVisible();
    await expect(sound).toHaveAttribute('aria-pressed', 'false');
  });
});
