import { expect, test, type Page } from '@playwright/test';

// The front door's tests lean on a few tools of their own (tests/earth.ts): a wait for the lines to
// come to rest, and a reading of what the Earth did after a hand let it go. A tool that says "at
// rest" or "it did not stray" of a page that is neither lets every test that leans on it pass with
// the page wrong, so the two that were found able to (break pass, 30 December 2026) are held here
// to the cases that showed it. The reading of the opening by the page's own frames (31 December
// 2026) is held to its cases the same way. Run `npm run build` first.

import { RATE, asleep, atSpeed, framesOf, leftAt, movedAfter, movedFrom, open, opening, ranAtSpeed, read, settledEnd, strayedFrom, turning, type Sample, type Watch } from './earth';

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

/** An opening as the watch keeps it, made by hand. The lights begin a second into the page's time, and
    every time given here is counted from then. A frame is [when it began, degrees the Earth had turned
    when it drew]: it runs at once, draws a millisecond in and ends at two (NaN for the degrees: it drew
    nothing). `lit` is the frame the lights showed all on in, and a timer of the watch's own is [when it
    was due, frames the page was waiting for]. */
const opened = (frames: [number, number][], lit: number, timers: [number, number][]): Watch =>
  ({
    live: 1000,
    lit: 1000 + frames[lit][0] + 2.1,
    ran: frames.map(([f]) => ({ f: 1000 + f, r: 1000 + f, e: 1002 + f })),
    s: frames.filter(([, deg]) => !Number.isNaN(deg)).map(([f, deg]) => ({ t: 1001 + f, f: 1000 + f, m: rot(deg) })),
    pulse: timers.map(([due, n]) => ({ due: 1000 + due, t: 1000 + due, n })),
  }) as unknown as Watch;
/** Degrees the page's ease (three seconds, or `ease`) has turned the Earth so many milliseconds in, drawn without a break. */
const turned = (ms: number, ease = 3): number => RATE * ease * (Math.min(1, ms / 1000 / ease) ** 3 - Math.min(1, ms / 1000 / ease) ** 4 / 2) + (RATE * Math.max(0, ms - 1000 * ease)) / 1000;
/** What a machine that draws sixty frames a second keeps of a page that takes `lights` ms over its
    lights, holds the view `hold` ms more and wakes itself `wake` ms after that. Such a page is asleep
    from three quarters of a second after the lights, and steps the turn in every frame once the hold is up.
    `ease`: seconds its turn takes to come up to speed. `jump`: degrees the Earth jumps as the turn sets off.
    `stall`: the turn stands still between these two times into its ease, in ms, and draws nothing.
    `run`: how long it is kept after the hold should have been over, in ms. */
const quick = ({ lights = 1500, hold = 1200, wake = 30, ease = 3, jump = 0, run = 640, stall = [0, 0] } = {}): Watch => {
  const lit = Math.ceil(lights / 16) * 16;
  const [up, sleeps] = [lit + 2 + hold, lit + 750];
  const wakes = Math.max(up + wake, sleeps);
  const frames: [number, number][] = [];
  let first = -1;
  // Kept until well after the hold should have been over and the turn has shown.
  const end = Math.max(wakes, lit + 1500) + run;
  for (let f = 0; f <= end; f += 16) {
    if (f > sleeps && f < wakes) continue;
    if (f >= up && first < 0) first = f;
    const t = f - first;
    const [a, b] = stall;
    frames.push([f, first < 0 ? 0 : t <= a || a === b ? jump + turned(t, ease) : t < b ? NaN : jump + turned(a, ease) + turned(t, ease) - turned(b, ease)]);
  }
  const timers: [number, number][] = [];
  for (let due = 50; due <= end; due += 50) timers.push([due, due > sleeps + 16 && due < wakes ? 0 : 1]);
  return opened(frames, lit / 16, timers);
};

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

  test('the opening is read off the frames the page was given: a slow machine that keeps the page’s times passes, and each way of being late or early is counted', () => {
    const right = { dark: 0, soon: 0, early: 0, waiting: 1, still: 0, ahead: 0, behind: 0 };
    // Sixty frames a second, and the page as it is: asleep through the end of its hold, woken by its timer.
    expect(opening(quick())).toEqual(right);
    // A machine like GitHub's slowest with the page as it is: a first frame of the lights five seconds
    // long, then a frame every 1.4 s. The turn shows 7.9 s after the lights began (seven was the limit
    // by the clock), and the page kept every time: lights on in the first frame it was given after 1.5 s,
    // the first step in the first frame after the hold, the turn seen in the next.
    expect(opening(opened([[100, 0], [5100, 0], [6500, 0.0001], [7900, 0.045]], 1, [[6650, 1]]))).toEqual(right);
    // The lights take twice their time: frames went by with them due on and not on.
    expect(opening(quick({ lights: 3000 })).dark).toBeGreaterThan(0);
    expect(opening(opened([[100, 0], [2000, 0], [3400, 0], [4800, 0.0001], [6200, 0.045]], 2, [[4950, 1]])).dark).toBe(1);
    // The hold is 0.8 s too long, or the timer that ends it 2 s late: a quick machine's page sleeps on.
    // No frame runs for the turn to be missing from, so only the page's not waiting for one shows it.
    expect(opening(quick({ hold: 2000 }))).toEqual({ ...right, waiting: 0 });
    expect(opening(quick({ wake: 2000 }))).toEqual({ ...right, waiting: 0 });
    // The same hold on the slow machine, which is awake all through: a frame runs with the hold over
    // (at 6.5 s), and the one after still does not show the turn. Both draws from then on are behind
    // what the ease gives from the frame that should have begun it.
    expect(opening(opened([[100, 0], [5100, 0], [6500, 0], [7900, 0.0001], [9300, 0.045]], 1, [[6650, 1]]))).toEqual({ ...right, still: 1, behind: 2 });
    // The hold is half its time. Quick: the turn is under way 0.6 s after the lights. Slow: its first
    // step, a ten-thousandth of a degree, is drawn 0.8 s after them, and the draw after it is ahead of
    // what the ease allows from the first frame that could have begun it.
    expect(opening(quick({ hold: 600 })).early).toBeGreaterThan(20);
    expect(opening(opened([[100, 0], [5100, 0], [5900, 0.0001], [7300, 0.045]], 1, [[6650, 1]]))).toEqual({ ...right, early: 1, ahead: 1 });
    // Two callbacks in one frame are one frame, over when the later is.
    expect(framesOf([{ f: 10, r: 11, e: 12 }, { f: 10, r: 13, e: 20 }, { f: 26, r: 27, e: 28 }])).toEqual([{ f: 10, r: 11, e: 20 }, { f: 26, r: 27, e: 28 }]);
    // A record that stops short says so, and is not read as a page on time.
    expect(() => opening(opened([[100, 0], [5100, 0]], 1, []))).toThrow(/not all in the record/);
    expect(() => opening(opened([[100, 0], [5100, 0], [6500, 0.0001], [7900, 0.045]], 1, [[6000, 1]]))).toThrow(/stops before the hold was over/);
  });

  // Break pass, 31 December 2026. Three pages at fault passed the four counts above and the rest of the
  // opening test: lights that come on too soon (in a fifth of their time, three runs in four), an Earth
  // that jumps as the turn sets off, and an ease that takes half as long again or twice as long. The
  // seven seconds by the clock had passed all three as well.
  test('the opening is held to its lights from both sides and to its ease from its first step: lights on too soon, a jump as the turn sets off and an ease too slow or too quick are counted', () => {
    const right = { dark: 0, soon: 0, early: 0, waiting: 1, still: 0, ahead: 0, behind: 0 };
    // The page as it is, kept all through its ease: at sixty frames a second, and on a machine like
    // GitHub's slowest, where the first step counts 64 ms and each frame after it half a second, at
    // the speed the ease has reached by the frame's end (0.0001, then 0.0556, 0.1729, 0.3192 degrees and so on).
    expect(opening(quick({ run: 4000 }))).toEqual(right);
    expect(opening(opened([[100, 0], [5100, 0], [6500, 0.0001], [7900, 0.0557], [9300, 0.2286], [10700, 0.5478], [12100, 1.009], [13500, 1.5747]], 1, [[6650, 1]]))).toEqual(right);
    // The same machine with a frame that fell as the hold ended (it began 1.22 s after the frame that showed
    // the lights on began, and the page counts its 1.2 s from that frame's end or later). The page may begin
    // its turn in that frame or in the next, and here it is the next: not behind.
    expect(opening(opened([[100, 0], [5100, 0], [6320, 0], [7720, 0.0001], [9120, 0.0557], [10520, 0.2286], [11920, 0.5478]], 1, [[6650, 1]]))).toEqual(right);
    // The lights are all on 0.3 s before their time, and in a fifth of it. Sixty frames a second: frames
    // began with them on and not yet due. A machine whose second frame of the lights begins 1.3 s after
    // they did: that frame showed them on, and a second and a half had not passed.
    expect(opening(quick({ lights: 1200 })).soon).toBe(16);
    expect(opening(quick({ lights: 300, run: 2000 })).soon).toBe(47);
    expect(opening(opened([[100, 0], [1300, 0], [2700, 0.0001], [4100, 0.0557], [5500, 0.2286]], 1, [[4250, 1]]))).toEqual({ ...right, soon: 1 });
    // Under 50 ms short is not counted: the watch notes the lights' beginning a moment after the page does.
    expect(opening(quick({ lights: 1460 })).soon).toBe(0);
    // The Earth jumps a hundredth of a degree as the turn sets off, then eases in as it should. Every
    // draw is that far ahead of the ease until the ease's own allowance covers it.
    expect(opening(quick({ jump: 0.01, run: 4000 }))).toEqual({ ...right, ahead: expect.any(Number) });
    expect(opening(quick({ jump: 0.01, run: 4000 })).ahead).toBeGreaterThan(10);
    // On the slow machine the jump is in the first frame with the hold over, and shows in the next as well.
    expect(opening(opened([[100, 0], [5100, 0], [6500, 0.0101], [7900, 0.0657], [9300, 0.2386]], 1, [[6650, 1]]))).toEqual({ ...right, ahead: 2 });
    // The ease takes six seconds, or four and a half, in place of three: the Earth is behind what three give.
    expect(opening(quick({ ease: 6, run: 4000 })).behind).toBeGreaterThan(100);
    expect(opening(quick({ ease: 6, run: 4000 })).ahead).toBe(0);
    expect(opening(quick({ ease: 4.5, run: 4000 })).behind).toBeGreaterThan(50);
    // The same six seconds on the slow machine (0.00003, then 0.0149, 0.0499 and 0.1011 degrees a frame).
    expect(opening(opened([[100, 0], [5100, 0], [6500, 0.00003], [7900, 0.0149], [9300, 0.0648], [10700, 0.1659]], 1, [[6650, 1]]))).toEqual({ ...right, behind: 3 });
    // The ease takes a second and a half: ahead.
    expect(opening(quick({ ease: 1.5, run: 4000 })).ahead).toBeGreaterThan(100);
    expect(opening(quick({ ease: 1.5, run: 4000 })).behind).toBe(0);
    // The turn stands still from 0.6 to 2.6 s into its ease and then goes on from where it stopped: no
    // draw is made while it stands, and every draw after is behind.
    expect(opening(quick({ stall: [600, 2600], run: 6000 })).behind).toBeGreaterThan(50);
    expect(opening(quick({ stall: [600, 2600], run: 6000 })).ahead).toBe(0);
  });

  test('the draws of a turn at speed are taken from where the page’s own count ends its ease, and waited for', () => {
    const run = (...at: number[]): Sample[] => at.map((t) => ({ t, f: t, m: rot(0) }));
    const times = (s: Sample[] | undefined): number[] | undefined => s?.map((x) => x.t);
    // A machine that keeps up, a draw every 0.4 s from a start at 1 s: the two seconds from 3.6 s after it.
    const even = run(...Array.from({ length: 21 }, (_, i) => 1000 + 400 * i));
    expect(times(atSpeed(even, 1000))).toEqual([4600, 5000, 5400, 5800, 6200, 6600]);
    // They are not read before the two seconds are over in the record.
    expect(atSpeed(even.slice(0, 15), 1000)).toBe(undefined);
    expect(times(atSpeed(even.slice(0, 16), 1000))).toEqual([4600, 5000, 5400, 5800, 6200, 6600]);
    // A machine that draws every 1.4 s. The page counts half a second for each draw, so its ease is over
    // eight draws after the start (11.2 s by the clock, where 3.6 s after the start it has counted one),
    // and two seconds hold fewer than three draws: the third is waited for.
    const slow = run(...Array.from({ length: 14 }, (_, i) => 1000 + 1400 * i));
    expect(times(atSpeed(slow, 1000))).toEqual([12200, 13600, 15000]);
    expect(atSpeed(slow.slice(0, 10), 1000)).toBe(undefined);
    // Nothing drawn since the start.
    expect(atSpeed(run(100, 200), 1000)).toBe(undefined);
  });

  // Break pass, 31 December 2026. As first built, the opening test's wait for its draws at speed read
  // the whole record at every look, the rotation of every draw with it, while the draws it was to judge
  // were being made, and the page's thread is held while a record is put together. In a quick window
  // with six browsers at work on four processors that put a draw late in its frame often enough for the
  // test's smoothness check to fail the page as it is in 8 runs of 48. The test as it stood before, which
  // asked the page its time and nothing more until the six seconds were up, passed 60 of 60.
  test('the wait for a turn’s draws at speed fetches no record while they are being made: it asks the page its time, then when each draw was made', async ({ page }) => {
    test.slow();
    await open(page);
    await turning(page);
    const live = (await read(page)).live;
    const start = live + (await movedAfter(page, live))!;
    // From here on every fetch of the whole record is counted: `read` copies each thing the watch keeps, and this with them.
    const fetched = (): Promise<number> => page.evaluate(() => (window as unknown as { ochFetched: number }).ochFetched);
    await page.evaluate(() => {
      const w = window as unknown as { ochWatch: object; ochFetched: number };
      w.ochFetched = 0;
      Object.defineProperty(w.ochWatch, 'fetched', { enumerable: true, get: () => ++w.ochFetched });
    });
    await ranAtSpeed(page, start);
    expect(await fetched(), 'times the whole record was fetched while the turn came up to speed and ran two seconds at it').toBe(0);
    // What was waited for is in the record, and a fetch of it is counted.
    const w = await read(page);
    expect(w.now - start).toBeGreaterThan(6000);
    expect(atSpeed(w.s, start)).toBeDefined();
    expect(await fetched()).toBe(1);
  });

  test('a timer of the watch’s own due after one of the page’s finds what the page’s timer left, on a thread too busy to run either on time', async ({ page }) => {
    test.setTimeout(120000);
    await open(page, { turn: 0, pulse: 50 });
    await asleep(page);
    // The page's timer is due in 100 ms and asks for frames from then on. The thread is busy from 40 ms
    // to 540: neither that timer nor the watch's own can go off when due.
    const { due, went } = await page.evaluate(
      () =>
        new Promise<{ due: number; went: number }>((done) => {
          const due = performance.now() + 100;
          window.setTimeout(() => {
            const went = performance.now();
            const more = (): void => void requestAnimationFrame(more);
            more();
            window.setTimeout(() => done({ due, went }), 600);
          }, 100);
          window.setTimeout(() => {
            const until = performance.now() + 500;
            while (performance.now() < until);
          }, 40);
        }),
    );
    expect(went - due, 'milliseconds late the page’s timer went off').toBeGreaterThan(300);
    const { pulse } = await read(page);
    const before = pulse.filter((x) => x.t < due - 100);
    const after = pulse.filter((x) => x.due >= due + 50);
    expect(before.slice(-5).map((x) => x.n), 'frames the sleeping page was waiting for').toEqual([0, 0, 0, 0, 0]);
    expect(after.length, 'timers of the watch’s own due after the page’s').toBeGreaterThan(3);
    for (const x of after) {
      expect(x.t, 'it went off after the page’s timer').toBeGreaterThanOrEqual(went);
      expect(x.n, 'frames the page was waiting for by then').toBeGreaterThan(0);
    }
  });
});
