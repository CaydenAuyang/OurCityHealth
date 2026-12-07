import { expect, test, type Page } from '@playwright/test';

// The pages the budgets apply to: every city page and one issue page per city.
const CITY_PAGES = ['/london/', '/new-york/', '/hong-kong/'];
const ISSUE_PAGES = ['/london/safety/', '/new-york/economy/', '/hong-kong/housing/'];
const PAGES = [...CITY_PAGES, ...ISSUE_PAGES];
const SCRIPT_BUDGET = 150 * 1024;

/** Record every canvas context a page asks for, before any of its script runs. */
const watchCanvas = (page: Page) =>
  page.addInitScript(() => {
    const asked: string[] = [];
    (window as unknown as { __contexts: string[] }).__contexts = asked;
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      asked.push(kind);
      return (original as (...a: unknown[]) => unknown).call(this, kind, ...rest);
    } as typeof original;
  });

for (const path of PAGES) {
  test.describe(path, () => {
    test('no WebGL, no canvas, and script under the budget', async ({ page }) => {
      await watchCanvas(page);
      let scriptBytes = 0;
      page.on('response', async (r) => {
        if (r.request().resourceType() === 'script') scriptBytes += (await r.body()).length;
      });
      await page.goto(path, { waitUntil: 'networkidle' });
      const inline = await page.evaluate(() => [...document.querySelectorAll('script:not([src]):not([type="application/json"])')].reduce((n, s) => n + (s.textContent?.length ?? 0), 0));
      expect(await page.locator('canvas').count()).toBe(0);
      expect(await page.evaluate(() => (window as unknown as { __contexts: string[] }).__contexts)).toEqual([]);
      // Uncompressed bytes, which is stricter than the transfer size the budget is written for.
      expect(scriptBytes + inline).toBeLessThan(SCRIPT_BUDGET);
    });

    test('no sideways scrolling', async ({ page }) => {
      await page.goto(path);
      const [doc, win] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      expect(doc).toBeLessThanOrEqual(win);
    });

    test('nothing at load comes from another origin', async ({ page, baseURL }) => {
      const foreign: string[] = [];
      page.on('request', (r) => {
        if (!r.url().startsWith(baseURL!) && !r.url().startsWith('data:')) foreign.push(r.url());
      });
      await page.goto(path, { waitUntil: 'networkidle' });
      expect(foreign).toEqual([]);
    });

    test('keyboard: the playhead can be driven from a stave', async ({ page }) => {
      await page.goto(path);
      const stave = page.locator('[data-stave]').first();
      // Reach the stave with Tab alone, as a keyboard user would.
      for (let i = 0; i < 40; i++) {
        await page.keyboard.press('Tab');
        if (await stave.evaluate((el) => el === document.activeElement)) break;
      }
      await expect(stave).toBeFocused();
      const readout = stave.locator('.stave__readout');
      const month = readout.locator('strong');
      await expect(readout).toBeVisible();
      await expect(stave.locator('.stave__cursor')).toBeVisible();
      await expect(stave).toHaveAttribute('data-loaded', '');

      await page.keyboard.press('Home');
      await expect(month).toHaveText('Jan 2015');
      await page.keyboard.press('ArrowRight');
      await expect(month).toHaveText('Feb 2015');
      await page.keyboard.press('Shift+ArrowRight');
      await expect(month).toHaveText('Feb 2016');
      await page.keyboard.press('ArrowLeft');
      await expect(month).toHaveText('Jan 2016');
      await page.keyboard.press('End');
      await expect(month).not.toHaveText('Jan 2016');
      // The readout is announced to screen readers.
      await expect(readout).toHaveAttribute('aria-live', 'polite');
      await page.keyboard.press('Escape');
      await expect(readout).toBeHidden();
    });

    test('reduced motion: lines are simply there', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto(path);
      const reveals = page.locator('[data-reveal]');
      const n = await reveals.count();
      expect(n).toBeGreaterThan(0);
      // Every stave is drawn at once, without waiting to be scrolled into view.
      await expect(page.locator('[data-reveal]:not(.is-in)')).toHaveCount(0);
      const longest = await page.evaluate(() => {
        const seconds = (v: string) => Math.max(...v.split(',').map((x) => (x.trim().endsWith('ms') ? parseFloat(x) / 1000 : parseFloat(x))));
        return Math.max(
          ...[...document.querySelectorAll('.stave__voices, .panel__lines, .stave__gap, .flip__inner')].map((el) => {
            const cs = getComputedStyle(el);
            return Math.max(seconds(cs.transitionDuration), seconds(cs.animationDuration));
          }),
        );
      });
      expect(longest).toBeLessThanOrEqual(0.01);
    });

    test('without script the page still reads in full', async ({ browser, baseURL }) => {
      const context = await browser.newContext({ javaScriptEnabled: false });
      const page = await context.newPage();
      await page.goto(baseURL + path);
      // Lines are not hidden waiting for a script to reveal them.
      const clipped = await page.locator('.stave__voices, .panel__lines').evaluateAll((els) => els.filter((el) => getComputedStyle(el).clipPath !== 'none').length);
      expect(clipped).toBe(0);
      await expect(page.locator('h1')).toBeVisible();
      await context.close();
    });
  });
}

for (const path of CITY_PAGES) {
  test(`${path} the playhead reads the same figure as the sentence`, async ({ page }) => {
    await page.goto(path);
    // News and search sentences give the average of the latest 12 months. With the playhead
    // at the latest month, the readout for the same voice must show the same figure.
    const rows = page.locator('.row');
    const count = await rows.count();
    let checked = 0;
    for (let i = 0; i < count; i++) {
      const row = rows.nth(i);
      for (const voice of ['news', 'search']) {
        const said = row.locator(`.att--${voice} data`).first();
        if ((await said.count()) === 0) continue;
        const stave = row.locator('[data-stave]');
        await stave.focus();
        await page.keyboard.press('End');
        await expect(stave).toHaveAttribute('data-loaded', '');
        await expect(stave.locator(`.stave__readout .r--${voice} b`)).toHaveText((await said.textContent())!.trim());
        checked++;
      }
    }
    expect(checked).toBeGreaterThan(0);
  });
}

for (const path of ISSUE_PAGES) {
  test.describe(`${path} card`, () => {
    test('keyboard: the card turns over and back', async ({ page }) => {
      await page.goto(path);
      const card = page.locator('[data-flip]').first();
      const front = card.locator('.flip__front');
      const back = card.locator('.flip__back');
      const toBack = front.getByRole('button', { name: 'How we know' });
      await toBack.focus();
      await page.keyboard.press('Enter');
      await expect(card).toHaveClass(/is-flipped/);
      // The hidden side is out of the tab order and the accessibility tree.
      expect(await front.evaluate((el) => (el as HTMLElement).inert)).toBe(true);
      expect(await back.evaluate((el) => (el as HTMLElement).inert)).toBe(false);
      await expect(back.getByRole('button', { name: 'Back to the reading' })).toBeFocused();
      await page.keyboard.press('Escape');
      await expect(card).not.toHaveClass(/is-flipped/);
      expect(await front.evaluate((el) => (el as HTMLElement).inert)).toBe(false);
      await expect(toBack).toBeFocused();
    });

    test('reduced motion: the sides swap with no turn', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto(path);
      const card = page.locator('[data-flip]').first();
      await card.getByRole('button', { name: 'How we know' }).click();
      await expect(card).toHaveClass(/is-flipped/);
      expect(await card.locator('.flip__inner').evaluate((el) => getComputedStyle(el).transform)).toBe('none');
      await expect(card.locator('.flip__back')).toBeVisible();
      await expect(card.locator('.flip__front')).toBeHidden();
    });

    test('without script both sides of the card show', async ({ browser, baseURL }) => {
      const context = await browser.newContext({ javaScriptEnabled: false });
      const page = await context.newPage();
      await page.goto(baseURL + path);
      await expect(page.locator('.flip__front').first()).toBeVisible();
      await expect(page.locator('.flip__back').first()).toBeVisible();
      await context.close();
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
