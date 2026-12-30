import { expect, test, type Page } from '@playwright/test';

// The front door's tests lean on a few tools of their own (tests/earth.ts): a wait for the lines to
// come to rest, and a reading of what the Earth did after a hand let it go. A tool that says "at
// rest" or "it did not stray" of a page that is neither lets every test that leans on it pass with
// the page wrong, so the two that were found able to (break pass, 30 December 2026) are held here
// to the cases that showed it. Run `npm run build` first.

import { asleep, leftAt, movedFrom, open, settledEnd, strayedFrom, type Sample } from './earth';

/** A rotation about the screen's own axis, stored by columns as the watch keeps them. */
const rot = (deg: number): number[] => {
  const [c, s] = [Math.cos((deg * Math.PI) / 180), Math.sin((deg * Math.PI) / 180)];
  return [c, s, 0, -s, c, 0, 0, 0, 1];
};
/** The degrees of one, as `rot` made it. */
const turnOf = (m: number[] | undefined): number => (m ? (Math.atan2(m[1], m[0]) * 180) / Math.PI : NaN);
const draws = (...at: [number, number][]): Sample[] => at.map(([t, deg], f) => ({ t, f, m: rot(deg) }));

/** Moves the lines' end a pixel to and fro every 30 ms from a timer, with no frame asked of the page:
    by writing the path again, or with nothing written, by a shift of the path itself. Returns once the
    first move is made. */
const shake = (page: Page, how: 'written' | 'shifted'): Promise<void> =>
  page.locator('[data-tie="official"]').evaluate((p: SVGPathElement, how) => {
    const d = p.getAttribute('d')!;
    const parts = d.split(' ');
    const x = Number(parts[parts.length - 2]);
    let n = 0;
    const step = (): void => {
      const by = n++ % 2 ? 0 : 1;
      if (how === 'written') {
        parts[parts.length - 2] = (x + by).toFixed(1);
        p.setAttribute('d', parts.join(' '));
      } else p.style.transform = by ? 'translate(1px, 0)' : '';
    };
    step();
    const timer = window.setInterval(step, 30);
    (window as unknown as { ochShake: () => void }).ochShake = () => {
      window.clearInterval(timer);
      p.setAttribute('d', d);
      p.style.transform = '';
    };
  }, how);
const calm = (page: Page): Promise<void> => page.evaluate(() => (window as unknown as { ochShake: () => void }).ochShake());

test.describe('the tests’ own tools', () => {
  test.use({ timezoneId: 'America/New_York' });
  test.beforeEach(({}, info) => {
    test.skip(info.project.name !== 'desktop', 'the tools are the same on a phone');
  });

  test('the wait for the lines to rest does not let go of lines that a timer keeps moving while the page sleeps', async ({ page }) => {
    test.setTimeout(120000);
    await open(page, { turn: 0 });
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await asleep(page);
    const rest = await settledEnd(page);
    expect(Number.isNaN(rest[0]), 'the lines are there').toBe(false);
    for (const how of ['written', 'shifted'] as const) {
      await shake(page, how);
      // The page asks for no frame all the while, so its sleep alone says nothing of the lines.
      await expect(settledEnd(page, 5000), `lines kept moving (${how}): the wait gave them as at rest`).rejects.toThrow(/strayed from one place/);
      await calm(page);
      // And with the timer gone it gives the end where it was.
      const again = await settledEnd(page);
      expect(Math.hypot(again[0] - rest[0], again[1] - rest[1]), `after the shaking (${how}): pixels from where the end was`).toBeLessThan(0.2);
    }
  });

  test('what the Earth did after a hand let it go is read from where the hand held it, not from the first draw after', () => {
    // A machine that draws while the hand holds still: moves to 350 ms, a draw at 400 with the whole
    // drag in it, the release at 700, and an Earth that jumps half a degree as it is let go.
    const jumps = draws([100, 0], [200, 5], [400, 9], [720, 9.5], [1000, 9.5], [5000, 9.5]);
    expect(turnOf(leftAt(jumps, 700, 350)), 'where the hand left it, in degrees').toBeCloseTo(9, 6);
    expect(strayedFrom(jumps, 700, 350, 4500), 'degrees it strayed in the 4500 ms after').toBeCloseTo(0.5, 6);
    expect(movedFrom(jumps, 700, 350), 'milliseconds before it moved').toBe(20);
    // The same hand on an Earth that stays where it was put, and turns again after six seconds.
    const stays = draws([100, 0], [200, 5], [400, 9], [720, 9], [5000, 9], [6750, 9.01], [6800, 9.03]);
    expect(strayedFrom(stays, 700, 350, 4500)).toBe(0);
    expect(movedFrom(stays, 700, 350)).toBe(6050);
    // A machine that drew nothing between the last move and the release: the first draw after shows
    // the last of the drag, and is the hand's.
    const slow = draws([100, 0], [200, 5], [900, 9], [2000, 9], [5000, 9]);
    expect(turnOf(leftAt(slow, 700, 350))).toBeCloseTo(9, 6);
    expect(strayedFrom(slow, 700, 350, 4500)).toBe(0);
    expect(movedFrom(slow, 700, 350)).toBe(null);
    // But from that draw on, a move is the Earth's.
    const slowJumps = draws([100, 0], [200, 5], [900, 9], [2000, 9.5]);
    expect(strayedFrom(slowJumps, 700, 350, 4500)).toBeCloseTo(0.5, 6);
    // No draw after the release at all: the last one before it.
    expect(turnOf(leftAt(draws([100, 0], [200, 5]), 700, 350))).toBeCloseTo(5, 6);
    // A draw at the very time of the last move may not have the move in it, and is not taken for the hand's.
    expect(turnOf(leftAt(draws([100, 0], [350, 8], [720, 9]), 700, 350))).toBeCloseTo(9, 6);
    // Nothing drawn: nothing to stray from.
    expect(leftAt([], 700, 350)).toBe(undefined);
    expect(strayedFrom([], 700, 350, 4500)).toBe(0);
    expect(movedFrom([], 700, 350)).toBe(null);
  });
});
