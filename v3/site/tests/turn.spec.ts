import { expect, test, type Page } from '@playwright/test';

// The front door's Earth turns slowly by itself (Cayden, 14 December 2026): it opens where the
// visitor's time zone puts it, then the view drifts from east to west, one turn in five minutes.
// It gives way to the visitor at once and starts again about six seconds after the last press,
// key, typed letter or focus, and two seconds after a mouse that was only moved comes to rest. A
// mouse lying still holds it only where a click would open a city: on a ringed light's own
// target, on the city's label or on the nearest-city button (Cayden, 15 December 2026). It stays
// off with reduced motion, without WebGL, for the still picture's own screenshot, in print, in a
// hidden tab and out of view.
//
// The turn is read from the picture itself: each time the globe is drawn it hands the graphics
// card the Earth's rotation (the uniform u_inv in scripts/globe.ts), and the watch below keeps
// every one with its time. The angle between two of them is how far the Earth turned between
// two draws, whatever the window or the machine's speed. Run `npm run build` first.

const RATE = 360 / 300;
/** `OCH_SLOW=250 npx playwright test tests/turn.spec.ts` runs every test here as a machine that
    wastes that many milliseconds on each frame it draws would: GitHub's draws the globe that slowly, and
    two faults showed only there. */
const DRAG = Number(process.env.OCH_SLOW) || 0;
/** A view of the South Pacific: no city with a page is in sight, so a press on the Earth opens nothing. */
const PACIFIC = { lat: -58, lon: -130 };

type Sample = { t: number; m: number[] };
/** `lit`: the page's own time when the lights were all on (`live` is when they began; a machine that draws
    a few frames a second takes longer over them). `move`, `first`, `down` and `up`: its time at the last
    pointer move it was sent, at the first since `first` was set to 0, and at the last press and release. */
type Watch = { live: number; lit: number; s: Sample[]; frames: number; draws: number; shift: number; hidden: boolean; move: number; first: number; down: number; up: number };
/** `slow`: milliseconds this machine wastes on every frame it draws, to stand in for one that draws a few frames a second. */
type Opts = { turn?: number; view?: { lat: number; lon: number }; still?: boolean; noWebGL?: boolean; slow?: number; drag?: number };

/** Before any of the page's script runs: count frames asked for and draws, and keep every rotation drawn. */
const watch = (page: Page, opts: Opts = {}) =>
  page.addInitScript((o) => {
    const w = window as unknown as { ochTurn?: number; ochView?: { lat: number; lon: number }; ochStill?: boolean; ochWatch: Watch };
    if (o.turn !== undefined) w.ochTurn = o.turn;
    if (o.view) w.ochView = o.view;
    if (o.still) w.ochStill = true;
    const rec: Watch = { live: 0, lit: 0, s: [], frames: 0, draws: 0, shift: 0, hidden: false, move: 0, first: 0, down: 0, up: 0 };
    // Heard before the page's own listeners, so a wait is timed from where it starts.
    addEventListener(
      'pointermove',
      () => {
        rec.move = performance.now();
        rec.first ||= rec.move;
      },
      { capture: true },
    );
    addEventListener('pointerdown', () => (rec.down = performance.now()), { capture: true });
    addEventListener('pointerup', () => (rec.up = performance.now()), { capture: true });
    const slow = o.slow ?? o.drag;
    let fresh = false;
    w.ochWatch = rec;
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) =>
      raf((t) => {
        rec.frames++;
        fresh = true;
        cb(t);
      });
    const names = new WeakMap<WebGLUniformLocation, string>();
    for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
      if (!C) continue;
      const find = C.prototype.getUniformLocation;
      C.prototype.getUniformLocation = function (program, name) {
        const at = find.call(this, program, name);
        if (at) names.set(at, name);
        return at;
      };
      const put = C.prototype.uniformMatrix3fv as (this: unknown, at: WebGLUniformLocation | null, t: boolean, v: Iterable<number>) => void;
      (C.prototype as unknown as { uniformMatrix3fv: typeof put }).uniformMatrix3fv = function (at, t, v) {
        if (at && names.get(at) === 'u_inv') {
          rec.s.push({ t: performance.now(), m: Array.from(v) });
          if (rec.s.length > 6000) rec.s.splice(0, 2000);
        }
        return put.call(this, at, t, v);
      };
      const draw = C.prototype.drawArrays;
      C.prototype.drawArrays = function (...a) {
        rec.draws++;
        // A slow machine is slow to draw: a frame that draws nothing costs it nothing.
        if (slow && fresh) for (const until = performance.now() + slow; performance.now() < until; );
        fresh = false;
        return draw.apply(this, a);
      };
    }
    if (o.noWebGL) {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
        return kind.includes('webgl') ? null : (original as (...a: unknown[]) => unknown).call(this, kind, ...rest);
      } as typeof original;
    }
    // When the lights begin to come on, and when they are all on.
    new MutationObserver(() => {
      if (!rec.live && document.querySelector('[data-earth].is-live')) rec.live = performance.now();
      if (!rec.lit && Number(document.querySelector<HTMLElement>('[data-earth]')?.style.getPropertyValue('--lit')) >= 1) rec.lit = performance.now();
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ['class', 'style'] });
    // Layout shifts the visitor did not cause.
    try {
      new PerformanceObserver((list) => {
        for (const e of list.getEntries() as (PerformanceEntry & { value: number; hadRecentInput: boolean })[]) if (!e.hadRecentInput) rec.shift += e.value;
      }).observe({ type: 'layout-shift', buffered: true });
    } catch {}
    // A tab that says it is hidden, for the test of that.
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (rec.hidden ? 'hidden' : 'visible') });
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => rec.hidden });
  }, { ...opts, drag: DRAG });

/** Degrees between two rotations: the turn that takes one to the other, read from its sine so a small turn is not lost in rounding. */
const angle = (a: number[], b: number[]): number => {
  // r = a times b transposed, both stored by columns.
  const r = (i: number, j: number): number => a[i] * b[j] + a[i + 3] * b[j + 3] + a[i + 6] * b[j + 6];
  const sin = Math.hypot(r(2, 1) - r(1, 2), r(0, 2) - r(2, 0), r(1, 0) - r(0, 1)) / 2;
  const cos = (r(0, 0) + r(1, 1) + r(2, 2) - 1) / 2;
  return (Math.atan2(sin, cos) * 180) / Math.PI;
};

const read = (page: Page): Promise<Watch & { now: number }> => page.evaluate(() => ({ ...(window as unknown as { ochWatch: Watch }).ochWatch, now: performance.now() }));
const now = (page: Page): Promise<number> => page.evaluate(() => performance.now());
/** The rotation on the screen at a time: the last one drawn at or before it. */
const at = (s: Sample[], t: number): number[] | undefined => {
  let hit: number[] | undefined;
  for (const x of s) {
    if (x.t > t) break;
    hit = x.m;
  }
  return hit ?? s[0]?.m;
};
/** Degrees the Earth has turned since a time. */
const turnedSince = async (page: Page, t: number): Promise<number> => {
  const w = await read(page);
  const from = at(w.s, t);
  const to = w.s[w.s.length - 1]?.m;
  return from && to ? angle(from, to) : 0;
};
/** How long after a time the Earth first moved, in milliseconds, or null if it has not. */
const movedAfter = async (page: Page, t: number): Promise<number | null> => {
  const w = await read(page);
  const from = at(w.s, t);
  if (!from) return null;
  for (const x of w.s) if (x.t > t && angle(from, x.m) > 0.002) return x.t - t;
  return null;
};

/** Degrees a second over a run of draws, from the first to the last by their own times. */
/** Where the lines end once they have stopped moving (two looks half a second apart agree). */
const settledEnd = async (page: Page, timeout = 30000): Promise<number[]> => {
  let a = await end(page);
  await expect
    .poll(
      async () => {
        const was = a;
        await page.waitForTimeout(500);
        a = await end(page);
        return Math.hypot(a[0] - was[0], a[1] - was[1]);
      },
      { message: 'pixels the lines’ end moved in half a second', timeout },
    )
    .toBeLessThan(0.2);
  return a;
};
const speed = (steps: Sample[]): number => {
  const [a, b] = [steps[0], steps[steps.length - 1]];
  return a && b && b.t > a.t ? angle(a.m, b.m) / ((b.t - a.t) / 1000) : 0;
};
/** Degrees a run of draws should cover at `rate`: by the clock, with half a second at most counted for one frame. */
const due = (steps: Sample[], rate: number): number => steps.slice(1).reduce((sum, x, i) => sum + (rate * Math.min(500, x.t - steps[i].t)) / 1000, 0);
/** Degrees a run of draws did cover, over what was due: 1 is one turn in five minutes by the clock. */
const kept = (steps: Sample[], rate: number): number => (steps.length > 1 ? angle(steps[0].m, steps[steps.length - 1].m) / due(steps, rate) : 0);
/** Every draw moved the Earth on, by no more than its share of the time since the one before (half a second's worth at most). */
const smooth = (steps: Sample[], rate: number): void => {
  for (let i = 1; i < steps.length; i++) {
    const step = angle(steps[i - 1].m, steps[i].m);
    const ms = Math.min(500, steps[i].t - steps[i - 1].t + 30);
    expect(step, 'degrees between two draws').toBeGreaterThan(0);
    expect(step, `degrees between two draws ${(steps[i].t - steps[i - 1].t).toFixed(0)} ms apart`).toBeLessThanOrEqual(((rate * ms) / 1000) * 1.1);
  }
};

const open = async (page: Page, opts: Opts = {}): Promise<void> => {
  await watch(page, opts);
  await page.goto('/', { waitUntil: 'networkidle' });
  if (!opts.noWebGL) await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
};
/** Waits until the Earth is turning by itself. */
const turning = (page: Page, timeout = 25000): Promise<void> =>
  expect
    .poll(
      async () => {
        const t = await now(page);
        await page.waitForTimeout(400);
        return turnedSince(page, t);
      },
      { message: 'degrees turned in the last 0.4 s', timeout },
    )
    .toBeGreaterThan(0.02);
/** The Earth does not turn at all for this long. */
const still = async (page: Page, ms: number, why: string): Promise<void> => {
  const t = await now(page);
  await page.waitForTimeout(ms);
  expect(await turnedSince(page, t), `${why}: degrees turned in ${ms} ms`).toBe(0);
};
/** After a hold ends at `t`, the Earth stays still and sets off again about six seconds later:
    or about two, after a mouse that was only moved (`wait`). */
const startsAgain = async (page: Page, t: number, why: string, wait = 6000): Promise<void> => {
  await expect.poll(() => movedAfter(page, t), { message: `${why}: the turn starts again`, timeout: 20000 }).not.toBeNull();
  const after = (await movedAfter(page, t))!;
  // The wait, and a little more for the first of the turn to show. A slow machine adds to it,
  // and is slow to tell the test the time the hold ended, which takes up to half a second off.
  // The two seconds are timed from the page's own note of the last move, and their most is
  // under the six seconds' least, so neither wait can pass for the other.
  expect(after, `${why}: milliseconds before it moved again`).toBeGreaterThanOrEqual(wait - 700);
  expect(after, `${why}: milliseconds before it moved again`).toBeLessThanOrEqual(wait === 6000 ? 9500 : wait + 2800);
};
/** Waits until the page has asked for no frame for 0.7 s: whatever was settling has settled, on a machine of any speed. */
const asleep = (page: Page, timeout = 40000): Promise<void> =>
  expect
    .poll(
      () =>
        page.evaluate(
          () =>
            new Promise<number>((done) => {
              const w = (window as unknown as { ochWatch: Watch }).ochWatch;
              const was = w.frames;
              setTimeout(() => done(w.frames - was), 700);
            }),
        ),
      { message: 'frames asked for in 0.7 s', timeout },
    )
    .toBe(0);
/** Brings the mouse to rest on the city's label and says where. The Earth may still be turning
    when the label is read, and a slow machine is slow to say where it stands, so the mouse goes
    straight to the label's middle, with no light passed on the way, until it is found lying on it. */
const ontoLabel = async (page: Page): Promise<[number, number]> => {
  const tag = page.locator('[data-earth-tag]');
  let at: [number, number] = [0, 0];
  await expect
    .poll(
      async () => {
        at = await tag.evaluate((el) => {
          const r = el.getBoundingClientRect();
          return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)] as [number, number];
        });
        await page.mouse.move(at[0], at[1]);
        return page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('[data-earth-tag]')), at);
      },
      { message: 'the mouse lies on the label', timeout: 20000 },
    )
    .toBe(true);
  return at;
};
const end = (page: Page): Promise<number[]> =>
  page.locator('[data-tie="official"]').evaluate((p: SVGPathElement) => {
    if (!p.getAttribute('d')) return [NaN, NaN];
    const q = p.getPointAtLength(p.getTotalLength()).matrixTransform(p.getScreenCTM()!);
    return [q.x, q.y];
  });

type Scouted = { x: number; y: number; opens: boolean; note: string };
/** Where a place `by` pixels from New York's light lies as the page opens in this window, read
    from a page of its own with the Earth held still. `opens`: a click there would open a city by
    the ringed lights' own targets (a press and its release in one breath, before the page has
    heard of any pointer, so the drop has chosen nothing). `note`: what the drop's note says once
    the pointer is there ("Toronto. No page yet" beside an unringed light). */
const scout = async (page: Page, by: readonly [number, number]): Promise<Scouted> => {
  const look = await page.context().newPage();
  await look.setViewportSize(page.viewportSize()!);
  await open(look, { turn: 0 });
  const tag = look.locator('[data-earth-tag]');
  await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
  expect(await tag.getAttribute('href')).toBe('/new-york/');
  const end = await settledEnd(look);
  const [x, y] = [Math.round(end[0] + by[0]), Math.round(end[1] + by[1])];
  const opens = await look.evaluate(
    ([px, py]) => {
      const canvas = document.querySelector('[data-earth-canvas]')!;
      for (const kind of ['pointerdown', 'pointerup'])
        canvas.dispatchEvent(new PointerEvent(kind, { pointerType: 'mouse', pointerId: 1, isPrimary: true, button: 0, buttons: kind === 'pointerdown' ? 1 : 0, clientX: px, clientY: py, bubbles: true }));
      return document.querySelector('[data-earth]')!.classList.contains('is-diving');
    },
    [x, y],
  );
  let note = '';
  if (!opens) {
    await look.mouse.move(x - 4, y - 30);
    await look.mouse.move(x, y, { steps: 3 });
    await look.waitForTimeout(700);
    note = await look.locator('[data-earth-note]').evaluate((el) => (el.classList.contains('is-on') ? (el.textContent ?? '') : ''));
  }
  await look.close();
  return { x, y, opens, note };
};
/** Opens the page with the mouse already lying at a place, and never moves it. Playwright's
    mouse tells a new page nothing until it is next asked to move, where a visitor's browser
    tells the page where the pointer lies: so the page is told, as soon as it is there and again
    as the lights begin. `told` is how. 'a move': the mouse is "moved" to the place it is already
    at. 'over': only the browser's word that something has come under the pointer, with no move
    at all, which is what a browser sends when a page arrives under a mouse left lying. */
const openParked = async (page: Page, x: number, y: number, told: 'a move' | 'over' = 'a move'): Promise<void> => {
  // The mouse comes to rest on the page before, as a visitor's does on the link or the tab they
  // came by. (Parked on an empty tab instead, the test's browser sends the new page a move at the
  // window's corner, which no mouse made.)
  await watch(page);
  await page.goto('/about/', { waitUntil: 'domcontentloaded' });
  await page.mouse.move(x, y);
  const tell = (): Promise<void> =>
    told === 'a move'
      ? page.mouse.move(x, y)
      : page.evaluate(([px, py]) => void document.elementFromPoint(px, py)?.dispatchEvent(new PointerEvent('pointerover', { pointerType: 'mouse', pointerId: 1, isPrimary: true, clientX: px, clientY: py, bubbles: true })), [x, y]);
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await tell();
  await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
  await tell();
};

test.describe('/ the Earth turns by itself', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('it opens on the visitor’s part of the world, holds while the lights come on, then turns east to west and eases up to one turn in five minutes', async ({ page }) => {
    test.slow();
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    expect(await tag.getAttribute('href')).toBe('/new-york/');
    await turning(page);
    // The ground goes from west to east, as the Earth's does: the city the lines run to moves to the right.
    const [x0] = await end(page);
    const href0 = await tag.getAttribute('href');
    await page.waitForTimeout(700);
    const [x1] = await end(page);
    if ((await tag.getAttribute('href')) === href0) expect(x1 - x0, 'pixels the labelled city moved to the right in 0.7 s').toBeGreaterThan(1);
    const live = (await read(page)).live;
    const start = live + (await movedAfter(page, live))!;
    // Let it run for six seconds from its start, then read the whole record.
    await expect.poll(async () => (await now(page)) - start, { timeout: 30000 }).toBeGreaterThan(6000);
    const w = await read(page);
    const deg = (a: number, b: number): number => angle(at(w.s, start + a)!, at(w.s, start + b)!);
    // The view it opened on is held while the lights come on (a second and a half) and a moment more.
    expect(start - live, 'milliseconds from the lights beginning to the first of the turn').toBeGreaterThanOrEqual(2600);
    expect(start - live).toBeLessThanOrEqual(7000);
    // It eases in: the first second covers a small part of what a second at speed covers.
    // At speed: one turn in five minutes by the clock, on a machine of any speed (GitHub's draws
    // the globe a few times a second). Read from the draws' own times, so a slow machine's long
    // gaps between draws do not blur it.
    const steps = w.s.filter((x) => x.t > start + 3600 && x.t <= start + 5600);
    const full = speed(steps);
    const gaps = steps.slice(1).map((x, i) => x.t - steps[i].t).sort((a, b) => a - b);
    const gap = gaps[Math.floor(gaps.length / 2)] ?? 0;
    expect(deg(0, 1000), 'degrees in its first second').toBeLessThan(full * 0.4);
    // (A frame that takes longer than half a second counts for half a second: `kept` allows for it.)
    expect(kept(steps, RATE), `share of one turn in five minutes kept at speed (a draw every ${gap.toFixed(0)} ms)`).toBeLessThanOrEqual(1.08);
    expect(kept(steps, RATE), `share of one turn in five minutes kept at speed (a draw every ${gap.toFixed(0)} ms)`).toBeGreaterThanOrEqual(0.9);
    // Smooth: every draw moved it on, and none by more than its share of time.
    smooth(steps, RATE);
  });

  // The frame loop counts no frame for more than 64 ms, which is right for a spring. The first
  // build turned the Earth by that count, so a machine drawing six frames a second went round at
  // four tenths of the speed, and GitHub's (a draw every 0.16 to 0.38 s) at a quarter down to a
  // twentieth. The turn keeps the clock's time instead, half a second at most for one frame.
  test('a machine that draws a few frames a second still goes round in five minutes, and a stall is not a jump', async ({ page }) => {
    test.slow();
    // Every frame drawn wastes 150 ms: about six frames a second.
    await open(page, { slow: Math.max(150, DRAG), view: PACIFIC });
    await turning(page);
    // Up to speed (three seconds by the clock), then six seconds of it.
    await page.waitForTimeout(3600);
    const t = await now(page);
    await page.waitForTimeout(6000);
    const w = await read(page);
    const steps = w.s.filter((x) => x.t > t && x.t <= t + 6000);
    const gaps = steps.slice(1).map((x, i) => x.t - steps[i].t).sort((a, b) => a - b);
    const gap = gaps[Math.floor(gaps.length / 2)];
    expect(gap, 'milliseconds between draws: the machine is slow').toBeGreaterThan(100);
    // By the clock, where the old count gave four tenths of it at six frames a second. A machine
    // slower still (GitHub's phone profile with this test's 150 ms on top: a draw every half
    // second and more) is held to half a second a frame, which `kept` allows for.
    expect(kept(steps, RATE), `share of one turn in five minutes kept (a draw every ${gap.toFixed(0)} ms)`).toBeGreaterThanOrEqual(0.9);
    expect(kept(steps, RATE), `share of one turn in five minutes kept (a draw every ${gap.toFixed(0)} ms)`).toBeLessThanOrEqual(1.08);
    if (gap < 400) expect(speed(steps), 'degrees a second at speed, six frames a second').toBeGreaterThanOrEqual(RATE * 0.9);
    smooth(steps, RATE);
    // The page does nothing at all for two seconds (a stall): the Earth is not thrown forward by them.
    const before = (await read(page)).s.length;
    await page.evaluate(() => {
      for (const until = performance.now() + 2000; performance.now() < until; );
    });
    await page.waitForTimeout(1200);
    const after = (await read(page)).s.slice(before - 1);
    const jump = Math.max(...after.slice(1).map((x, i) => angle(after[i].m, x.m)));
    expect(after.length).toBeGreaterThan(2);
    expect(jump, 'the largest step between two draws across a two-second stall, in degrees').toBeLessThanOrEqual(RATE * 0.5 * 1.05);
  });

  test('it goes all the way round: the city it opened on comes back under its label', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the same code turns both');
    test.setTimeout(90000);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    // One turn in nine seconds, so the test does not take five minutes.
    await open(page, { turn: 40 });
    const name = page.locator('[data-earth-tag-name]');
    await expect(name).toHaveText('New York', { timeout: 15000 });
    await expect.poll(() => name.textContent(), { message: 'the label moves on to another city', timeout: 30000 }).not.toBe('New York');
    await expect.poll(async () => (await page.locator('[data-earth-tag]').getAttribute('class'))?.includes('is-on') && (await name.textContent()), { message: 'New York comes round again', timeout: 60000 }).toBe('New York');
    expect(errors).toEqual([]);
  });

  for (const cause of ['a key press', 'a press on the Earth', 'focus in the search field'] as const) {
    test(`${cause} stops it at once, and it starts again about six seconds later`, async ({ page }, info) => {
      test.setTimeout(90000);
      await open(page, { view: PACIFIC });
      await turning(page);
      if (cause === 'a key press') {
        // The page notes the moment of each key press, so the wait is timed where it happens.
        await page.evaluate(() => addEventListener('keydown', () => ((window as unknown as { keyAt: number }).keyAt = performance.now()), { capture: true }));
        /** Frames asked for and draws made inside the page, from `from` to `to` milliseconds after the last key. */
        const count = (from: number, to: number): Promise<{ frames: number; draws: number; key: number }> =>
          page.evaluate(
            ([a, b]) =>
              new Promise<{ frames: number; draws: number; key: number }>((done) => {
                const w = window as unknown as { keyAt: number; ochWatch: Watch };
                setTimeout(
                  () => {
                    const was = { frames: w.ochWatch.frames, draws: w.ochWatch.draws };
                    setTimeout(() => done({ frames: w.ochWatch.frames - was.frames, draws: w.ochWatch.draws - was.draws, key: w.keyAt }), b - a);
                  },
                  Math.max(0, w.keyAt + a - performance.now()),
                );
              }),
            [from, to],
          );
        const before = await read(page);
        expect(before.draws).toBeGreaterThan(0);
        // The first key stops the turn at once.
        await page.keyboard.press('Shift');
        const first = await page.evaluate(() => (window as unknown as { keyAt: number }).keyAt);
        // What the page's opening left in motion (the label and the lines settling) runs out, with
        // a key every few seconds to keep the turn held: then the page is at rest.
        let quiet = await count(1200, 2700);
        for (let i = 0; i < 20 && quiet.frames > 0; i++) {
          await page.keyboard.press('Shift');
          quiet = await count(1200, 2700);
        }
        expect(quiet.frames, 'frames asked for once the opening has settled, with the turn held').toBe(0);
        expect(await turnedSince(page, first), `${cause}: degrees turned while it was held`).toBe(0);
        // And it waits out its six seconds asleep: a timer brings it back, not a loop that asks
        // for frame after frame. Counted from 2.7 to 4.7 seconds after the last key.
        const wait = await count(2700, 4700);
        expect(wait.frames, 'frames asked for in two seconds of the wait').toBeLessThanOrEqual(1);
        expect(wait.draws, 'draws in two seconds of the wait').toBe(0);
        expect(new URL(page.url()).pathname).toBe('/');
        await startsAgain(page, wait.key, cause);
        return;
      }
      if (cause === 'focus in the search field') await page.locator('#earth-find').focus();
      else {
        // The middle of the picture, where no ringed light is: a click with a mouse, a tap on a phone.
        const { width, height } = page.viewportSize()!;
        if (info.project.name === 'phone') await page.touchscreen.tap(width * 0.5, height * 0.3);
        else await page.mouse.click(width * 0.6, height * 0.4);
      }
      const t = await now(page);
      await still(page, 4500, cause);
      expect(new URL(page.url()).pathname).toBe('/');
      await startsAgain(page, t, cause);
    });
  }

  test('a drag takes the Earth from the turn, and the turn starts again about six seconds after it is let go', async ({ page, browserName }, info) => {
    test.skip(info.project.name === 'phone' && browserName !== 'chromium', 'real touches are sent through Chromium’s protocol');
    test.setTimeout(90000);
    await open(page, { view: PACIFIC });
    await turning(page);
    const { width, height } = page.viewportSize()!;
    const [x, y] = [Math.round(width * 0.6), Math.round(height * 0.35)];
    const from = await now(page);
    if (info.project.name === 'phone') {
      const cdp = await page.context().newCDPSession(page);
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      for (let i = 1; i <= 10; i++) {
        await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x - i * 9, y }] });
        await page.waitForTimeout(16);
      }
      // Held a moment before it is let go, so the Earth is put down and not thrown.
      await page.waitForTimeout(300);
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x - 90, y, { steps: 10 });
      await page.waitForTimeout(300);
      await page.mouse.up();
    }
    // The hand moved it, and by far more than the turn would have in that time.
    expect(await turnedSince(page, from), 'degrees the drag turned it').toBeGreaterThan(2);
    const t = await now(page);
    await still(page, 4500, 'after the drag');
    await startsAgain(page, t, 'after the drag');
  });

  test('focus on the globe holds it for as long as the focus stays, and the arrow keys still step from city to city', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    test.setTimeout(120000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    // The Tab key brings focus to the globe from the control before it, as a keyboard does.
    await page.locator('[data-earth-turn]').focus();
    await page.keyboard.press('Tab');
    await expect(page.locator('.earth__globe')).toBeFocused();
    // Longer than the six seconds: a keyboard's choice is never turned away from under it.
    const first = await end(page);
    await still(page, 8000, 'with focus on the globe');
    const held = await end(page);
    expect(Math.hypot(held[0] - first[0], held[1] - first[1]), 'pixels the labelled city moved').toBeLessThan(0.5);
    // Mid-turn, each arrow steps to another city, brings it to the middle of the lit picture, and it stays there.
    const { width, height } = page.viewportSize()!;
    let last = await tag.getAttribute('href');
    for (const key of ['ArrowLeft', 'ArrowLeft']) {
      await page.keyboard.press(key);
      await expect.poll(async () => ((await tag.getAttribute('class')) ?? '').includes('is-on') && (await tag.getAttribute('href')) !== last, { timeout: 15000 }).toBe(true);
      // The Earth turns to the city and comes to rest (slowly, on a slow machine).
      const a = await settledEnd(page);
      expect(Math.hypot(a[0] - width * 0.6, a[1] - height * 0.42), `after ${key} the lines end at ${Math.round(a[0])}, ${Math.round(a[1])}`).toBeLessThan(60);
      await page.waitForTimeout(7000);
      const b = await end(page);
      expect(Math.hypot(b[0] - a[0], b[1] - a[1]), 'pixels the city stepped to moved in seven seconds').toBeLessThan(0.5);
      last = await tag.getAttribute('href');
    }
    // Focus leaves: six seconds later the Earth turns again.
    await page.evaluate(() => (document.activeElement as HTMLElement).blur());
    const t = await now(page);
    await startsAgain(page, t, 'after focus left the globe');
    // And Enter still opens the labelled city mid-turn.
    await page.locator('.earth__globe').focus();
    const href = (await tag.getAttribute('href'))!;
    await page.keyboard.press('Enter');
    await page.waitForURL(`**${href}`, { timeout: 15000 });
  });

  test('a pointer on a ringed light stops it at once, the light stays under the pointer, and it starts again two seconds after the pointer leaves', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    // The pointer goes to where the three lines end: the ringed light of the labelled city.
    const [x, y] = await end(page);
    await page.mouse.move(x - 30, y + 40);
    await page.mouse.move(x + 2, y + 2, { steps: 5 });
    // The drop takes the ringed light under it: that city's, or on a slow machine its neighbour's,
    // the Earth having turned on while the pointer was on its way. The lines run to it and settle.
    const [x0, y0] = await settledEnd(page);
    const href = await tag.getAttribute('href');
    expect(Math.hypot(x0 - x, y0 - y), 'pixels from the pointer to the light the lines run to').toBeLessThan(80);
    // Well past six seconds: it does not start again while the pointer rests there.
    await still(page, 9000, 'with the pointer on a ringed light');
    const [x1, y1] = await end(page);
    expect(Math.hypot(x1 - x0, y1 - y0), 'pixels the light moved under the resting pointer').toBeLessThan(0.5);
    expect(await tag.getAttribute('href')).toBe(href);
    // The label holds it too.
    await tag.hover();
    await still(page, 7000, 'with the pointer on the city’s label');
    // Out to the sky above the Earth, where there is no light. The pointer was only moved, never
    // pressed: the turn comes back two seconds after it stops, timed from the page's own note of
    // the last move.
    await page.mouse.move(page.viewportSize()!.width * 0.04, 110, { steps: 8 });
    await page.waitForTimeout(300);
    await startsAgain(page, (await read(page)).move, 'after the pointer left', 2000);
  });

  test('the turn alone never puts a light under a resting pointer: it takes one only when the pointer moves', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    // The middle of the North Pacific, and a turn fast enough to bring Asia under the pointer in a few seconds.
    await open(page, { view: { lat: 10, lon: -165 }, turn: 20 });
    const { width, height } = page.viewportSize()!;
    const [x, y] = [width * 0.6, height * 0.3];
    await page.mouse.move(x - 40, y - 20);
    await page.mouse.move(x, y, { steps: 4 });
    await turning(page);
    // Up to speed.
    await page.waitForTimeout(3500);
    // Eight seconds: more than a third of the way round, with the lit coasts of Asia passing under the drop.
    for (let i = 0; i < 8; i++) {
      const t = await now(page);
      await page.waitForTimeout(1000);
      expect(await turnedSince(page, t), `degrees turned in second ${i + 1} with the pointer lying still`).toBeGreaterThan(4);
      await expect(page.locator('[data-earth-note]')).not.toHaveClass(/is-on/);
    }
    // The pointer stirs, by more than the three pixels a trembling mouse is allowed: its moving
    // stops the Earth at once, and now the nearest light under the drop is taken.
    await expect
      .poll(
        async () => {
          await page.mouse.move(x + 6, y);
          await page.mouse.move(x, y);
          await page.waitForTimeout(250);
          const t = await now(page);
          await page.waitForTimeout(300);
          return turnedSince(page, t);
        },
        { message: 'degrees turned in 0.3 s after the pointer stirred', timeout: 40000 },
      )
      .toBe(0);
  });

  test('over a view with no page the instruction names the nearest city, keeps naming the nearest as the Earth turns, and its button still turns to it', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the same code names the city on both');
    test.setTimeout(120000);
    await open(page, { view: PACIFIC, turn: 12 });
    const earth = page.locator('[data-earth]');
    const nearest = page.locator('[data-earth-nearest]');
    await expect(earth).toHaveClass(/is-empty/, { timeout: 15000 });
    await turning(page);
    const names = new Set<string>();
    await expect
      .poll(
        async () => {
          const [empty, name] = await earth.evaluate((el) => [el.classList.contains('is-empty'), el.querySelector('[data-earth-nearest]')?.textContent ?? '']);
          if (empty && name) names.add(name as string);
          return names.size;
        },
        { message: 'different cities named as the Earth turned', timeout: 40000, intervals: [300] },
      )
      .toBeGreaterThanOrEqual(2);
    // With the pointer on the button the Earth holds still, so the name pressed is the name read.
    await expect(earth).toHaveClass(/is-empty/, { timeout: 30000 });
    await nearest.hover();
    await still(page, 1500, 'with the pointer on the nearest-city button');
    const name = ((await nearest.textContent()) ?? '').trim();
    expect(name.length).toBeGreaterThan(1);
    await nearest.click();
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await expect(page.locator('[data-earth-tag-name]')).toHaveText(name);
    await expect(earth).not.toHaveClass(/is-empty/);
  });

  test('the visitor’s own switch stops it for good and lets it go again, by mouse or by keyboard', async ({ page }, info) => {
    test.setTimeout(90000);
    await open(page);
    const button = page.locator('[data-earth-turn]');
    await expect(button).toBeVisible();
    await expect(button).toHaveText('Hold it still');
    await turning(page);
    if (info.project.name === 'phone') await button.tap();
    else await button.click();
    await expect(button).toHaveText('Let it turn');
    // Well past the six seconds: stopped is stopped, and the page is at rest.
    await still(page, 8000, 'after "Hold it still"');
    await asleep(page);
    const a = await read(page);
    await page.waitForTimeout(1500);
    const b = await read(page);
    expect(b.frames - a.frames, 'frames asked for at rest').toBeLessThanOrEqual(1);
    expect(b.draws - a.draws, 'draws at rest').toBe(0);
    await button.focus();
    await page.keyboard.press('Enter');
    await expect(button).toHaveText('Hold it still');
    // Asked to turn, it sets off without the six seconds.
    const t = await now(page);
    await expect.poll(() => movedAfter(page, t), { timeout: 15000 }).not.toBeNull();
    expect((await movedAfter(page, t))!, 'milliseconds before it moved').toBeLessThan(3000);
  });

  test('with reduced motion it never turns, shows no switch and asks for no frames; switched off and on again while the page is open, it follows', async ({ page }) => {
    test.setTimeout(90000);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await open(page);
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await expect(page.locator('[data-earth-turn]')).toBeHidden();
    await page.waitForTimeout(8000);
    await asleep(page);
    const w = await read(page);
    expect(w.draws, 'the globe was drawn').toBeGreaterThan(0);
    expect(angle(w.s[0].m, w.s[w.s.length - 1].m), 'degrees turned in eight seconds').toBe(0);
    await page.waitForTimeout(1500);
    const rest = await read(page);
    expect(rest.frames - w.frames, 'frames asked for at rest').toBeLessThanOrEqual(1);
    expect(rest.draws - w.draws, 'draws at rest').toBe(0);
    // The setting changes while the page is open: the Earth sets off, and stops when it changes back.
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await turning(page);
    await expect(page.locator('[data-earth-turn]')).toBeVisible();
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.waitForTimeout(200);
    await still(page, 3000, 'with reduced motion switched on mid-turn');
  });

  test('without WebGL the still is all there is: no switch, no frames', async ({ page }) => {
    await open(page, { noWebGL: true });
    await expect(page.locator('.earth__still img')).toBeVisible({ timeout: 15000 });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-still/);
    await expect(page.locator('[data-earth-turn]')).toBeHidden();
    await page.waitForTimeout(8000);
    const a = await read(page);
    await page.waitForTimeout(1500);
    const b = await read(page);
    expect(b.frames - a.frames, 'frames asked for').toBeLessThanOrEqual(1);
    expect(b.draws).toBe(0);
  });

  test('for the still picture’s own screenshot it stays where it opened', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'tools/still.mjs opens its own windows');
    await open(page, { still: true });
    const earth = page.locator('[data-earth]');
    // At rest the page writes down the view the picture is taken from (tools/still.mjs waits for this).
    await expect.poll(() => earth.getAttribute('data-view'), { timeout: 30000 }).toBeTruthy();
    const view = await earth.getAttribute('data-view');
    await page.waitForTimeout(8000);
    const w = await read(page);
    expect(angle(w.s[0].m, w.s[w.s.length - 1].m), 'degrees turned').toBe(0);
    expect(await earth.getAttribute('data-view')).toBe(view);
    await page.waitForTimeout(1500);
    expect((await read(page)).draws - w.draws, 'draws at rest').toBe(0);
  });

  test('in print it stops, and goes on when the page is back on the screen', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the same code on both');
    test.setTimeout(90000);
    await open(page);
    await turning(page);
    await page.emulateMedia({ media: 'print' });
    await page.waitForTimeout(200);
    await still(page, 3000, 'in print');
    await expect(page.locator('[data-earth-turn]')).toBeHidden();
    await page.emulateMedia({ media: 'screen' });
    await turning(page);
    // The browser's own word that a print is starting does the same.
    await page.evaluate(() => window.dispatchEvent(new Event('beforeprint')));
    await page.waitForTimeout(100);
    await still(page, 3000, 'between beforeprint and afterprint');
    await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
    await turning(page);
  });

  test('in a hidden tab it stops and asks for no frames, and eases in again when the tab comes back', async ({ page }) => {
    test.setTimeout(90000);
    await open(page);
    await turning(page);
    // The opening has its own few seconds of settling (the drop's springs come to rest off the
    // picture), which is not the turn's doing: let it pass.
    await page.waitForTimeout(4000);
    // The test's browser goes on handing out frames to a page that says it is hidden, so this
    // shows the page itself stops asking, and does not lean on the browser to starve it.
    const hide = (hidden: boolean): Promise<void> =>
      page.evaluate((h) => {
        (window as unknown as { ochWatch: Watch }).ochWatch.hidden = h;
        document.dispatchEvent(new Event('visibilitychange'));
      }, hidden);
    await hide(true);
    const hid = await now(page);
    await asleep(page);
    expect(await turnedSince(page, hid + 300), 'degrees turned once the tab was hidden').toBe(0);
    const a = await read(page);
    await still(page, 3000, 'in a hidden tab');
    const b = await read(page);
    expect(b.frames - a.frames, 'frames asked for in three seconds hidden').toBeLessThanOrEqual(1);
    expect(b.draws - a.draws, 'draws in three seconds hidden').toBe(0);
    const t = await now(page);
    await hide(false);
    await turning(page);
    // It comes back from rest, not at full speed.
    const w = await read(page);
    const first = w.s.find((x) => x.t > t && angle(at(w.s, t)!, x.m) > 0.002)!;
    const next = w.s.find((x) => x.t > first.t + 300);
    if (next) expect(angle(first.m, next.m) / ((next.t - first.t) / 1000), 'degrees a second just after it came back').toBeLessThan(RATE * 0.6);
  });

  test('scrolled out of view it stops, the page asks for no frames and draws nothing, and it turns again when scrolled back', async ({ page }) => {
    test.setTimeout(90000);
    await open(page);
    await turning(page);
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    // The scroll itself asks for a frame or two (the story below draws by scroll position).
    await page.waitForTimeout(2000);
    await asleep(page);
    const a = await read(page);
    await still(page, 4000, 'out of view');
    const b = await read(page);
    expect(b.frames - a.frames, 'frames asked for in four seconds out of view').toBeLessThanOrEqual(1);
    expect(b.draws - a.draws, 'draws in four seconds out of view').toBe(0);
    await page.evaluate(() => window.scrollTo(0, 0));
    await turning(page);
  });

  test('the turn moves nothing in the layout, fetches nothing and stores nothing', async ({ page }) => {
    test.setTimeout(90000);
    const asked: string[] = [];
    // One turn in twelve seconds: every state of the first screen goes by, the ocean's instruction among them.
    await open(page, { turn: 30 });
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    page.on('request', (r) => asked.push(r.url()));
    // Where the words stand: the masthead, the key, the search field, the instruction and the switch.
    type Boxes = { state: string; at: string };
    type Kept = { ochBoxes: () => Boxes; ochPassed: Boxes[] };
    // The page also reads them itself each time the first screen changes state. At this speed the
    // view with no page lasts well under a second (0.7 to 1.0 s measured), and a machine that
    // draws three frames a second answers the test less often than that: asked only every half
    // second, it let that state go by unseen in two whole runs of this file as a slow machine.
    await page.locator('[data-earth]').evaluate((el) => {
      const k = window as unknown as Kept;
      k.ochBoxes = () => ({
        state: el.classList.contains('is-empty') ? 'no page in view' : 'a city labelled',
        at: ['.mast', '.earth__key', '.earth__in--find', '[data-earth-hint]', '[data-earth-turn]']
          .map((q) => {
            const r = document.querySelector(q)!.getBoundingClientRect();
            // The instruction is as wide as its words, which change; where it starts and how tall it is must not.
            return `${q} ${r.left.toFixed(1)},${r.top.toFixed(1)} ${q === '.mast' || q === '[data-earth-turn]' ? `${r.width.toFixed(1)}x${r.height.toFixed(1)}` : `h${r.height.toFixed(1)}`}`;
          })
          .join(' | '),
      });
      k.ochPassed = [];
      let was = el.classList.contains('is-empty');
      new MutationObserver(() => {
        const is = el.classList.contains('is-empty');
        if (is !== was) k.ochPassed.push(k.ochBoxes());
        was = is;
      }).observe(el, { attributes: true, attributeFilter: ['class'] });
    });
    const boxes = (): Promise<Boxes> => page.evaluate(() => (window as unknown as Kept).ochBoxes());
    const first = await boxes();
    const seen = new Set<string>();
    for (let i = 0; i < 28; i++) {
      await page.waitForTimeout(500);
      const b = await boxes();
      seen.add(b.state);
      // Exactly where they were: not a pixel's move as cities come and go and the instruction changes.
      expect(b.at, `with ${b.state}`).toBe(first.at);
    }
    for (const b of await page.evaluate(() => (window as unknown as Kept).ochPassed)) {
      seen.add(b.state);
      expect(b.at, `as the first screen came to ${b.state}`).toBe(first.at);
    }
    const w = await read(page);
    expect([...seen].sort(), 'both states of the instruction went by').toEqual(['a city labelled', 'no page in view']);
    // What the browser still counts is inside the label and the instruction as their words
    // change: a name of another length moves the full stop after it and the "Open" beside it
    // (about 0.005 over a whole turn on a phone). The site's budget for a page is 0.05.
    expect(w.shift, 'layout shift over a whole turn').toBeLessThan(0.02);
    expect(asked, 'requests made while it turned').toEqual([]);
    // The switch keeps its state for the visit only.
    await page.locator('[data-earth-turn]').click();
    expect(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie])).toEqual([0, 0, '']);
  });

  // A small phone on its side (667 by 331) has no height for the switch's own line: with it the
  // label stood on the masthead. There the switch ends the instruction's line, at the right edge.
  test('on a small phone held sideways the switch shares the instruction’s line and neither moves as the Earth turns', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'a phone on its side is still a phone');
    test.setTimeout(90000);
    await page.setViewportSize({ width: 667, height: 331 });
    await open(page, { turn: 30 });
    await turning(page);
    const boxes = (): Promise<{ state: string; hint: number[]; turn: number[]; field: number; mast: number }> =>
      page.locator('[data-earth]').evaluate((el) => {
        const box = (q: string): number[] => {
          const r = document.querySelector(q)!.getBoundingClientRect();
          return [r.left, r.top, r.right, r.bottom].map((v) => Math.round(v * 10) / 10);
        };
        return {
          state: el.classList.contains('is-empty') ? 'no page in view' : 'a city labelled',
          hint: box('[data-earth-hint]'),
          turn: box('[data-earth-turn]'),
          field: box('.earth__in--find')[3],
          mast: box('.mast')[3],
        };
      });
    const first = await boxes();
    // One line: the switch is inside the instruction's own height, at its right end, in the window.
    expect(first.hint[3] - first.hint[1]).toBeLessThan(30);
    expect(first.turn[1]).toBeGreaterThanOrEqual(first.hint[1] - 12);
    expect(first.turn[3]).toBeLessThanOrEqual(first.hint[3] + 12);
    expect(first.turn[2]).toBeLessThanOrEqual(667);
    expect(first.field).toBeLessThanOrEqual(331);
    const seen = new Set<string>();
    for (let i = 0; i < 28; i++) {
      await page.waitForTimeout(500);
      const b = await boxes();
      seen.add(b.state);
      expect([b.hint, b.turn, b.field, b.mast], `with ${b.state}`).toEqual([first.hint, first.turn, first.field, first.mast]);
    }
    expect([...seen].sort(), 'both states of the instruction went by').toEqual(['a city labelled', 'no page in view']);
  });
});

// A mouse usually comes to rest on the globe, which fills the first screen. While the Earth was
// still the page looked every frame for a light near a pointer that was not moving, and any light
// within reach of the drop, ringed or not, held the turn: so most visitors with a mouse never saw
// it start (Cayden, 15 December 2026). Now a pointer lying still holds the turn only where a click
// would open a city, and a mouse that was only moved gives the turn back two seconds after it stops.
test.describe('/ the turn under a resting mouse', () => {
  test.use({ timezoneId: 'America/New_York' });

  // Every light in the United States has a page, so the whole country is within the drop's reach
  // of a ringed light (86 pixels on a wide window): the place is between their targets, not on one.
  for (const [w, h, by, where] of [
    [1440, 900, [-106, -7], 'over the lit United States (Pennsylvania, between Columbus and Baltimore)'],
    [390, 844, [-152, 73], 'over the lit United States (Mississippi, in reach of Memphis)'],
    [1440, 900, [-108, -61], 'beside an unringed light (Toronto)'],
  ] as const) {
    test(`at ${w} by ${h}, with the mouse parked ${where} from before the page loads, the turn sets off within five seconds of the lights coming on`, async ({ page }, info) => {
      test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
      test.setTimeout(120000);
      await page.setViewportSize({ width: w, height: h });
      const at = await scout(page, by);
      expect(at.opens, `a click at ${at.x}, ${at.y} would open a city: the place is on a ringed light’s target (if a new page has come to it, move the place)`).toBe(false);
      if (where.includes('unringed')) expect(at.note, 'the drop’s note at the place').toMatch(/No page yet/);
      await openParked(page, at.x, at.y);
      const live = (await read(page)).live;
      await expect.poll(() => movedAfter(page, live), { message: 'the turn sets off with the mouse lying still on the globe', timeout: 20000 }).not.toBeNull();
      const after = (await movedAfter(page, live))!;
      const lit = (await read(page)).lit;
      // The lights take a second and a half to come on, and the opening view is held a moment more.
      expect(after, 'milliseconds from the lights beginning to the first of the turn').toBeGreaterThanOrEqual(2600);
      // Timed from the lights being on by the page's own clock, not from a second and a half after
      // they began: a machine that draws a few frames a second is slower to bring them on (GitHub's
      // took about five seconds over it, and the turn with no pointer at all is given seven there).
      expect(lit, 'the lights were seen to be on').toBeGreaterThan(live);
      expect(live + after - lit, 'milliseconds from the lights being on to the first of the turn').toBeLessThanOrEqual(5000);
      // And it goes on turning under the mouse: lights pass under the drop, ringed ones among
      // them at this latitude, and none of them stops it.
      await page.waitForTimeout(3400);
      const t = await now(page);
      await page.waitForTimeout(4000);
      const steps = (await read(page)).s.filter((x) => x.t > t);
      expect(kept(steps, RATE), 'share of one turn in five minutes kept over four seconds under the resting mouse').toBeGreaterThanOrEqual(0.9);
      expect(new URL(page.url()).pathname).toBe('/');
    });
  }

  for (const told of ['a move', 'over'] as const) {
    test(`with the mouse parked on a ringed light from before the page loads${told === 'over' ? ', and the page told of it by no move at all,' : ''} the Earth stays put, and a click there opens that city`, async ({ page }, info) => {
      test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
      test.setTimeout(120000);
      await page.setViewportSize({ width: 1440, height: 900 });
      const at = await scout(page, [2, 2]);
      expect(at.opens, 'a click two pixels from New York’s light opens a city').toBe(true);
      await openParked(page, at.x, at.y, told);
      // Through the lights' coming on, the moment the turn would set off, and well past the six seconds.
      await still(page, 11000, 'with the mouse parked on a ringed light');
      await expect(page.locator('[data-earth-tag]')).toHaveAttribute('href', '/new-york/');
      // The press comes where the mouse lies: it has still not moved.
      await page.mouse.down();
      await page.mouse.up();
      await page.waitForURL('**/new-york/', { timeout: 15000 });
    });
  }

  // The label is not parked on from before the page loads: where it will stand, a mouse lying
  // within the drop's reach of another ringed light (Boston, beside New York's label) takes the
  // lines to that light as the page opens, and the label goes with them. That is the drop's own
  // rule and older than the turn. So the mouse comes to the label once it is there.
  test('with the mouse lying on the city’s label the Earth stays put, and a click there opens that city', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    await ontoLabel(page);
    const href = (await tag.getAttribute('href'))!;
    // Well past the two seconds a move is given, and the six of a press.
    await still(page, 9000, 'with the mouse lying on the label');
    expect(await tag.getAttribute('href')).toBe(href);
    await page.mouse.down();
    await page.mouse.up();
    await page.waitForURL(`**${href}`, { timeout: 15000 });
  });

  // "On the label" was only ever learned from a move. A mouse lying on the label when the lines
  // left for another city went on holding the turn from a label that was no longer under it.
  test('the label carried away from under a mouse lying still no longer holds the turn', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    // The mouse goes to the label and lies there: the Earth holds for it.
    const [px, py] = await ontoLabel(page);
    await still(page, 3500, 'with the mouse on the label');
    // A city across the world is asked for by name, with the keyboard only: the Earth turns to it
    // and the label goes with the lines.
    await page.locator('#earth-find').pressSequentially('Tokyo');
    await expect(page.locator('[data-earth-tag-name]')).toHaveText('Tokyo', { timeout: 15000 });
    await settledEnd(page);
    expect(await page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('[data-earth-tag]')), [px, py]), 'the label is still under the mouse').toBe(false);
    // The name is cleared. Nothing is in hand now, and the mouse has not moved since it lay on the label.
    await page.keyboard.press('Escape');
    const t = await now(page);
    await startsAgain(page, t, 'after the name was cleared');
  });

  test('a mouse moved across the Earth without a press stops the turn only while it moves: it comes back two seconds after the mouse stops, and six after a press', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a mouse can move with no button down; a finger cannot');
    test.setTimeout(150000);
    // The South Pacific: no light in reach and no city to open, so nothing but the moving is in play.
    await open(page, { view: PACIFIC });
    await turning(page);
    const { width, height } = page.viewportSize()!;
    const [x, y] = [Math.round(width * 0.4), Math.round(height * 0.3)];
    await page.evaluate(() => ((window as unknown as { ochWatch: Watch }).ochWatch.first = 0));
    // A second and more of moving, a step every eighty milliseconds.
    for (let i = 0; i <= 14; i++) {
      await page.mouse.move(x + i * 24, y + i * 3);
      await page.waitForTimeout(80);
    }
    const moved = await read(page);
    expect(moved.move - moved.first, 'milliseconds the mouse was moving').toBeGreaterThan(1000);
    // From the first move the page heard to the last, and after, the Earth did not turn at all.
    expect(angle(at(moved.s, moved.first)!, moved.s[moved.s.length - 1].m), 'degrees turned while the mouse moved').toBe(0);
    await startsAgain(page, moved.move, 'after the mouse stopped', 2000);
    // Timed inside the page, the two seconds are whole.
    expect((await movedAfter(page, moved.move))!, 'milliseconds from the last move to the first of the turn').toBeGreaterThanOrEqual(1950);
    await turning(page);
    // A press where the mouse lies (it opens nothing here): six seconds from its release.
    await page.mouse.down();
    await page.mouse.up();
    const pressed = await read(page);
    await startsAgain(page, pressed.up, 'after a press');
    expect(pressed.move, 'the press moved nothing').toBe(moved.move);
    await turning(page);
    // And a move during the six seconds does not cut them short.
    await page.mouse.down();
    await page.mouse.up();
    const again = (await read(page)).up;
    await page.waitForTimeout(1000);
    await page.mouse.move(x + 200, y + 60, { steps: 4 });
    await startsAgain(page, again, 'after a press and then a move');
  });

  // A mouse on a desk is not perfectly still, and some trackpads send moves that go nowhere. A
  // move counts once the pointer is more than three pixels from where it last counted.
  test('a mouse that trembles by a pixel, or reports a move without moving, is a mouse at rest: the turn sets off under it and goes on', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await open(page, { view: PACIFIC });
    await turning(page);
    const { width, height } = page.viewportSize()!;
    const [x, y] = [Math.round(width * 0.5), Math.round(height * 0.3)];
    // One real move, which stops the turn. Then the mouse trembles where it lies, without a pause.
    await page.mouse.move(x - 80, y - 20);
    await page.mouse.move(x, y, { steps: 4 });
    const real = (await read(page)).move;
    const tremble = [[0, 0], [1, 0], [1, 1], [0, 1], [-1, 0], [-1, -1], [0, 0], [0, 0]];
    let k = 0;
    const shake = async (ms: number): Promise<void> => {
      for (const until = Date.now() + ms; Date.now() < until; k++) {
        await page.mouse.move(x + tremble[k % 8][0], y + tremble[k % 8][1]);
        await page.waitForTimeout(60);
      }
    };
    await shake(5500);
    expect((await read(page)).move, 'the page was sent the trembling as moves').toBeGreaterThan(real + 4000);
    const after = await movedAfter(page, real);
    expect(after, 'the turn set off under the trembling mouse').not.toBeNull();
    expect(after!, 'milliseconds from the last real move to the first of the turn').toBeGreaterThanOrEqual(1950);
    expect(after!, 'milliseconds from the last real move to the first of the turn').toBeLessThanOrEqual(4800);
    // Up to speed, and four more seconds of trembling: it keeps the clock's time.
    await shake(1500);
    const t = await now(page);
    await shake(4000);
    const steps = (await read(page)).s.filter((s) => s.t > t);
    expect(kept(steps, RATE), 'share of one turn in five minutes kept under the trembling mouse').toBeGreaterThanOrEqual(0.9);
  });
});

// The break pass (a thread that built none of the turn, 14 December 2026): what the turn does
// when something goes wrong or is done by halves. Each of these failed before its fix.
test.describe('/ the turn when things go wrong', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('while the browser has taken the picture’s memory away the turn waits: the lines stay on their city and the page comes to rest, and it turns again when the picture is back', async ({ page }) => {
    test.setTimeout(90000);
    await open(page);
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    const lost = await page.evaluate(() => {
      const gl = document.querySelector<HTMLCanvasElement>('[data-earth-canvas]')!.getContext('webgl')!;
      const ext = gl.getExtension('WEBGL_lose_context');
      (window as unknown as { ochLose: typeof ext }).ochLose = ext;
      ext?.loseContext();
      return ext ? true : null;
    });
    test.skip(lost === null, 'this browser cannot be asked to give up a context');
    await expect.poll(() => page.evaluate(() => document.querySelector<HTMLCanvasElement>('[data-earth-canvas]')!.getContext('webgl')!.isContextLost())).toBe(true);
    // What the opening left in motion settles, the loop finds nothing changing and goes to rest:
    // on a machine of any speed. While the turn went on with no picture it never did.
    await asleep(page);
    const a = await read(page);
    const from = await end(page);
    await page.waitForTimeout(3000);
    const b = await read(page);
    const to = await end(page);
    // With no picture to draw, a turn would carry the lines and the label across an empty window.
    expect(Math.hypot(to[0] - from[0], to[1] - from[1]), 'pixels the lines’ end moved in three seconds with no picture').toBeLessThan(0.5);
    expect(b.frames - a.frames, 'frames asked for in three seconds with no picture').toBeLessThanOrEqual(1);
    expect(b.draws - a.draws, 'draws in three seconds with no picture').toBe(0);
    const t = await now(page);
    await page.evaluate(() => (window as unknown as { ochLose: WEBGL_lose_context }).ochLose.restoreContext());
    await turning(page);
    // It comes back from rest, not at full speed.
    const w = await read(page);
    const first = w.s.find((x) => x.t > t && angle(at(w.s, t)!, x.m) > 0.002)!;
    const next = w.s.find((x) => x.t > first.t + 300);
    if (next) expect(angle(first.m, next.m) / ((next.t - first.t) / 1000), 'degrees a second just after the picture came back').toBeLessThan(RATE * 0.6);
  });

  for (const button of ['right', 'middle'] as const) {
    test(`a press with the ${button} button on a ringed light opens nothing and does not take the Earth in hand`, async ({ page }, info) => {
      test.skip(info.project.name !== 'desktop', 'a mouse has these buttons');
      // Held still, so the press lands on the light.
      await open(page, { turn: 0 });
      const tag = page.locator('[data-earth-tag]');
      await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
      const [x, y] = await settledEnd(page);
      await page.mouse.move(x - 40, y + 30);
      await page.mouse.move(x + 1, y + 1, { steps: 4 });
      await page.waitForTimeout(300);
      const t = await now(page);
      await page.mouse.click(x + 1, y + 1, { button });
      await page.waitForTimeout(3000);
      expect(new URL(page.url()).pathname, 'the page it is on three seconds later').toBe('/');
      await expect(page.locator('[data-earth]')).not.toHaveClass(/is-dragging|is-diving/);
      // And the mouse moving on, with no button down, does not drag the Earth along.
      await page.mouse.move(x + 140, y + 20, { steps: 6 });
      await page.waitForTimeout(300);
      expect(await turnedSince(page, t), 'degrees the Earth moved').toBe(0);
    });
  }

  test('a press whose release the page never hears does not leave the Earth in the hand: it does not follow the bare pointer, and the turn comes back', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a mouse can move with no button down; a finger cannot');
    test.setTimeout(90000);
    await open(page, { view: PACIFIC });
    await turning(page);
    const { width, height } = page.viewportSize()!;
    const [x, y] = [Math.round(width * 0.6), Math.round(height * 0.35)];
    await page.mouse.move(x, y);
    // The release goes missing, as it does when the browser's own menu opens on the press (a Mac's
    // Control-click) or another window takes the mouse: the page's listeners are never told.
    await page.evaluate(() => {
      for (const kind of ['pointerup', 'pointercancel']) addEventListener(kind, (e) => e.stopImmediatePropagation(), { capture: true, once: true });
    });
    await page.mouse.down();
    await page.mouse.up();
    await page.waitForTimeout(400);
    const t = await now(page);
    await page.mouse.move(x + 150, y + 10, { steps: 8 });
    await page.waitForTimeout(400);
    expect(await turnedSince(page, t), 'degrees the Earth followed a pointer with no button down').toBe(0);
    await expect(page.locator('[data-earth]')).not.toHaveClass(/is-dragging/);
    await startsAgain(page, t, 'after a press with no release');
  });

  test('a pointer lying still fetches nothing when the turn carries the city’s label under it; a pointer that moves onto the label still fetches its page ahead', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    const asked: string[] = [];
    page.on('request', (r) => asked.push(new URL(r.url()).pathname));
    // A little to the right of the label, on its row: the ground goes from left to right and brings
    // the label to the pointer. The Earth is held with the switch, by keyboard, while the pointer is
    // put down: on a slow machine the label had reached the place before the pointer did, the pointer
    // moved onto it, and its page was fetched for that honest reason. Then the Earth is let go and the
    // label's coming is watched from inside the page, so a slow machine does not miss the few seconds
    // it spends there. On a light the pointer would hold the Earth, and the lines may leave for
    // another city first: then the next place along is tried, from where the label is by then.
    const button = page.locator('[data-earth-turn]');
    let [x, y, came] = [0, 0, false];
    for (const dx of [24, 60, 100]) {
      await button.focus();
      await page.keyboard.press('Enter');
      await expect(button).toHaveText('Let it turn');
      await settledEnd(page);
      await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
      const box = (await tag.boundingBox())!;
      [x, y] = [Math.round(box.x + box.width + dx), Math.round(box.y + box.height / 2)];
      await page.mouse.move(x - 3, y - 90);
      await page.mouse.move(x, y, { steps: 3 });
      expect(await page.evaluate(([px, py]) => Boolean(document.elementFromPoint(px, py)?.closest('[data-earth-tag]')), [x, y]), 'the pointer was put down on the label').toBe(false);
      // Nothing the pointer did on its way counts: from here on it lies still.
      await page.waitForTimeout(300);
      asked.length = 0;
      await page.keyboard.press('Enter');
      await expect(button).toHaveText('Hold it still');
      came = await page.evaluate(
        ([px, py]) =>
          new Promise<boolean>((done) => {
            const from = performance.now();
            const look = (): void => {
              if (document.elementFromPoint(px, py)?.closest('[data-earth-tag]')) done(true);
              else if (performance.now() - from > 12000) done(false);
              else setTimeout(look, 50);
            };
            look();
          }),
        [x, y],
      );
      if (came) break;
    }
    expect(came, 'the turn carries the label under the pointer').toBe(true);
    await page.waitForTimeout(1500);
    // The browser tells the page a link has come under the pointer, and the shell fetches a link's
    // page ahead when a pointer comes to it. Here the link came to the pointer: nobody asked.
    expect(asked, 'pages fetched with the pointer lying still').toEqual([]);
    // The pointer moves on the label: that is the visitor's doing, and the page is fetched ahead.
    // The Earth is held again while the pointer is on its way, so the label is where it was read.
    await page.keyboard.press('Enter');
    await expect(button).toHaveText('Let it turn');
    await settledEnd(page);
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    const on = (await tag.boundingBox())!;
    await page.mouse.move(on.x + on.width / 2, on.y + on.height / 2, { steps: 3 });
    const href = (await tag.getAttribute('href'))!;
    await expect.poll(() => asked, { message: 'the label’s page is fetched ahead once the pointer moves on it', timeout: 10000 }).toContain(href);
    // Let go again, the Earth holds for the pointer on its label.
    await page.keyboard.press('Enter');
    await expect(button).toHaveText('Hold it still');
    await page.waitForTimeout(300);
    await still(page, 2500, 'with the pointer moved onto the label');
  });

  test('a mouse that moves onto any link still has its page fetched ahead, and so does a finger that comes down on one', async ({ page }, info) => {
    await page.goto('/about/', { waitUntil: 'networkidle' });
    const asked: string[] = [];
    page.on('request', (r) => asked.push(new URL(r.url()).pathname));
    const link = page.locator('a[href="/methods/"]:visible').first();
    await link.scrollIntoViewIfNeeded();
    const box = (await link.boundingBox())!;
    if (info.project.name === 'phone') {
      // The finger comes down and the page is asked for before the tap has become a click.
      await page.evaluate(() => addEventListener('click', (e) => e.preventDefault(), { capture: true }));
      await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2);
    } else {
      await page.mouse.move(box.x + box.width / 2, box.y - 40);
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 4 });
    }
    await expect.poll(() => asked, { timeout: 10000 }).toContain('/methods/');
  });

  // Seen from some time zones a city comes into reach in the top corner of a phone's window, where
  // no place beside it is clear of the masthead, the window's edge and the lines. The label then
  // stood on the masthead, across the site's name. That was so before the turn, after a visitor's
  // own drag; the turn brings it up with nobody touching anything.
  for (const [w, h, view, city] of [
    [800, 360, { lat: -16.637, lon: -50.897 }, 'Columbus'],
    [390, 844, { lat: -5.538, lon: -74.039 }, 'New York'],
  ] as const) {
    test(`at ${w} by ${h} the city’s label is never on the masthead: with no clear place beside ${city} it is left out, and it comes back as the Earth turns on`, async ({ page }, info) => {
      test.skip(info.project.name !== 'phone', 'these are a phone’s windows');
      test.setTimeout(90000);
      await page.setViewportSize({ width: w, height: h });
      // Two and a half times the real speed, so the city is carried clear of the corner within the test.
      await open(page, { view, turn: 3 });
      await expect(page.locator('[data-tie="official"]')).toHaveAttribute('d', /\S/, { timeout: 15000 });
      const first = (await page.locator('[data-earth-tag-name]').textContent()) ?? '';
      // Looked at from inside the page, ten times a second for fifteen seconds by the clock, so a
      // slow machine sees as much of the turn as a fast one.
      const seen = await page.evaluate(
        () =>
          new Promise<{ name: string; over: number }[]>((done) => {
            const tag = document.querySelector<HTMLElement>('[data-earth-tag]')!;
            const mast = document.querySelector('.mast')!;
            const out: { name: string; over: number }[] = [];
            const from = performance.now();
            const look = (): void => {
              if (tag.classList.contains('is-on') && !tag.hidden)
                out.push({ name: tag.querySelector('[data-earth-tag-name]')?.textContent ?? '', over: mast.getBoundingClientRect().bottom - tag.getBoundingClientRect().top });
              if (performance.now() - from < 15000) setTimeout(look, 100);
              else done(out);
            };
            look();
          }),
      );
      // The place rule lets the label's own padding touch the masthead's box (4 px); its words stay clear.
      for (const l of seen) expect(l.over, `pixels ${l.name}’s label stands into the masthead`).toBeLessThanOrEqual(4.5);
      const shown = new Set(seen.map((l) => l.name));
      // The lines ran to the city all along; its name was left out only while there was no place for it.
      expect([...shown], `labels shown in fifteen seconds (the first city in reach was ${first})`).not.toEqual([]);
    });
  }

  test('with only a strip of the first screen left in view the Earth does not turn and the page asks for no frames; scrolled back to most of it, it turns again', async ({ page }) => {
    test.setTimeout(90000);
    await open(page);
    await turning(page);
    const tall = await page.locator('[data-earth]').evaluate((el) => el.getBoundingClientRect().height);
    // The story's first words are on the screen and a fifth of the Earth is left above them.
    await page.evaluate((y) => window.scrollTo(0, y), Math.round(tall * 0.8));
    // As the turn stops the lines may swing once to another city (a second or so), and then the
    // loop goes to rest. While the turn went on behind the strip it never did.
    await asleep(page);
    const a = await read(page);
    await still(page, 4000, 'with a fifth of the first screen in view');
    const b = await read(page);
    expect(b.frames - a.frames, 'frames asked for in four seconds').toBeLessThanOrEqual(1);
    expect(b.draws - a.draws, 'draws in four seconds').toBe(0);
    await page.evaluate((y) => window.scrollTo(0, y), Math.round(tall * 0.3));
    await turning(page);
  });
});

// The break pass on the resting mouse (a thread that built none of it, 15 December 2026). Each of
// the first seven failed on the build as it was handed over and passes with its fix; the last is a
// guard on the fixes themselves.
test.describe('/ the resting mouse when things go wrong', () => {
  test.use({ timezoneId: 'America/New_York' });

  /** A hand resting on a mouse: a pixel this way and that, with moves that go nowhere among them. */
  const TREMBLE = [[0, 0], [1, 0], [1, 1], [0, 1], [-1, 0], [-1, -1], [0, 0], [0, 0]];
  const hide = (page: Page, hidden: boolean): Promise<void> =>
    page.evaluate((h) => {
      (window as unknown as { ochWatch: Watch }).ochWatch.hidden = h;
      document.dispatchEvent(new Event('visibilitychange'));
    }, hidden);

  // A trembling mouse sends moves, and the page took "on the label" from every move it heard: so
  // the first label the turn carried under a hand resting on a mouse stopped the Earth for good,
  // and the shell, which fetches a link's page ahead when a mouse moves on it, fetched that city's
  // page with nobody asking.
  test('a mouse that trembles is at rest for the label too: the turn carries the city’s label under it, the Earth turns on and the label’s page is not fetched', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(180000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    const asked: string[] = [];
    page.on('request', (r) => asked.push(new URL(r.url()).pathname));
    const button = page.locator('[data-earth-turn]');
    let [x, y, came, k] = [0, 0, false, 0];
    const shake = async (): Promise<void> => {
      await page.mouse.move(x + TREMBLE[k % 8][0], y + TREMBLE[k++ % 8][1]);
      await page.waitForTimeout(60);
    };
    // As in the test of the still pointer above: the Earth is held with the switch, by keyboard,
    // while the mouse is put down a little to the right of the label, then let go. The mouse
    // trembles from then on, and the label's coming is watched from inside the page.
    for (const dx of [24, 60, 100]) {
      await button.focus();
      await page.keyboard.press('Enter');
      await expect(button).toHaveText('Let it turn');
      await settledEnd(page);
      await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
      const box = (await tag.boundingBox())!;
      [x, y] = [Math.round(box.x + box.width + dx), Math.round(box.y + box.height / 2)];
      await page.mouse.move(x - 3, y - 90);
      await page.mouse.move(x, y, { steps: 3 });
      expect(await page.evaluate(([px, py]) => Boolean(document.elementFromPoint(px, py)?.closest('[data-earth-tag]')), [x, y]), 'the mouse was put down on the label').toBe(false);
      await page.waitForTimeout(300);
      asked.length = 0;
      await page.keyboard.press('Enter');
      await expect(button).toHaveText('Hold it still');
      let seen: boolean | undefined;
      void page
        .evaluate(
          ([px, py]) =>
            new Promise<boolean>((done) => {
              const from = performance.now();
              const look = (): void => {
                // Anywhere the trembling takes the mouse.
                if (document.elementFromPoint(px, py)?.closest('[data-earth-tag]') && document.elementFromPoint(px + 1, py)?.closest('[data-earth-tag]')) done(true);
                else if (performance.now() - from > 12000) done(false);
                else setTimeout(look, 50);
              };
              look();
            }),
          [x, y],
        )
        .then((v) => (seen = v));
      while (seen === undefined) await shake();
      came = seen;
      if (came) break;
    }
    expect(came, 'the turn carries the label under the trembling mouse').toBe(true);
    const t = await now(page);
    for (const until = Date.now() + 3000; Date.now() < until; ) await shake();
    expect.soft(await turnedSince(page, t), 'degrees turned in three seconds with the label under the trembling mouse').toBeGreaterThan(0.5);
    expect.soft(asked, 'pages fetched with the mouse only trembling').toEqual([]);
    // The hand takes the mouse and moves it on the label: now the Earth holds, and the page is fetched ahead.
    await button.focus();
    await page.keyboard.press('Enter');
    await expect(button).toHaveText('Let it turn');
    await settledEnd(page);
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    // Straight onto the label, read again until the mouse lies on it (a path there passes lights,
    // the drop takes one and the label goes to it), then a move on the label itself that is no
    // tremble: the label's middle may lie within three pixels of where the mouse last counted.
    const [lx, ly] = await ontoLabel(page);
    await page.mouse.move(lx + 8, ly);
    await page.mouse.move(lx, ly);
    const href = (await tag.getAttribute('href'))!;
    await expect.poll(() => asked, { message: 'the label’s page is fetched ahead once the mouse really moves on it', timeout: 10000 }).toContain(href);
    await page.keyboard.press('Enter');
    await expect(button).toHaveText('Hold it still');
    await page.waitForTimeout(300);
    await still(page, 2500, 'with the mouse moved onto the label');
  });

  // The shell fetches a link's page ahead when a mouse moves on it. The first move a page hears
  // from a mouse left lying on a link since before the page opened is a hand's tremble, a pixel:
  // the mouse has not come to the link, and the link's page was fetched all the same.
  test('a mouse left lying on a masthead link since before the page opened, and trembling there, fetches nothing: the link’s page is fetched once the mouse really moves on it', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await watch(page);
    // The masthead is the same on the page before, so the link's place is read there.
    await page.goto('/about/', { waitUntil: 'domcontentloaded' });
    const box = (await page.locator('.mast__nav a[href="/rankings/"]').boundingBox())!;
    const [x, y] = [Math.round(box.x + box.width / 2), Math.round(box.y + box.height / 2)];
    await page.mouse.move(x, y);
    const asked: string[] = [];
    page.on('request', (r) => asked.push(new URL(r.url()).pathname));
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
    expect(await page.evaluate(([px, py]) => (document.elementFromPoint(px, py)?.closest('a') as HTMLAnchorElement | null)?.pathname, [x, y]), 'the mouse lies on the Rankings link').toBe('/rankings/');
    await page.waitForTimeout(1500);
    asked.length = 0;
    for (let k = 0, until = Date.now() + 2500; Date.now() < until; k++) {
      await page.mouse.move(x + TREMBLE[k % 8][0], y + TREMBLE[k % 8][1]);
      await page.waitForTimeout(60);
    }
    expect.soft(asked, 'pages fetched while the mouse only trembles on the link').toEqual([]);
    // The hand takes the mouse and moves it along the link.
    await page.mouse.move(x + 8, y, { steps: 2 });
    await expect.poll(() => asked, { message: 'the link’s page is fetched ahead once the mouse really moves on it', timeout: 10000 }).toContain('/rankings/');
  });

  // The pointer's place on the Earth was kept from its last move. A page scrolled under a mouse
  // that did not move left the place where it had been: a mouse parked on a ringed light went on
  // holding the Earth from a light that was no longer under it, where a click opened nothing.
  test('the page scrolled a little under a mouse parked on a ringed light: the light is no longer under it, and the turn comes back two seconds later', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await page.setViewportSize({ width: 1440, height: 900 });
    const at = await scout(page, [2, 2]);
    expect(at.opens, 'a click two pixels from New York’s light opens a city').toBe(true);
    await openParked(page, at.x, at.y);
    await still(page, 6000, 'with the mouse parked on a ringed light');
    // A notch or two of the wheel: most of the first screen is still in the window.
    await page.mouse.wheel(0, 160);
    await expect.poll(() => page.evaluate(() => scrollY), { timeout: 10000 }).toBeGreaterThanOrEqual(150);
    const t = await now(page);
    await startsAgain(page, t, 'after the light was scrolled out from under the mouse', 2000);
    expect(new URL(page.url()).pathname).toBe('/');
  });

  test('the page scrolled a little under a mouse lying still brings a ringed light under it: the Earth holds, and a click there opens that city', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await page.setViewportSize({ width: 1440, height: 900 });
    // 158 pixels above New York's light, clear of every ringed light's target: the wheel brings the light up to it.
    const at = await scout(page, [2, -158]);
    expect(at.opens, `a click at ${at.x}, ${at.y} would open a city: the place is on a ringed light’s target (move the place)`).toBe(false);
    expect(at.y, 'the place is below the masthead').toBeGreaterThan(72);
    await openParked(page, at.x, at.y);
    // While the lights are still coming on, before the turn would set off.
    await page.mouse.wheel(0, 160);
    await expect.poll(() => page.evaluate(() => scrollY), { timeout: 10000 }).toBeGreaterThanOrEqual(150);
    await still(page, 9000, 'with New York’s light scrolled under the mouse');
    await page.mouse.down();
    await page.mouse.up();
    await page.waitForURL('**/new-york/', { timeout: 15000 });
  });

  // The page looked at where the pointer lay whenever the Earth was at rest. So a ringed light
  // the turn itself had carried under a parked mouse, which rightly did not stop the turn, held
  // the Earth for good as soon as anything else stopped it for a moment: a key, a tab that came
  // back. Of sixteen such pauses with the mouse parked over the eastern United States the Earth
  // never set off again after five. The mouse had chosen nothing.
  for (const pause of ['a key is pressed', 'the tab is hidden and shown again'] as const) {
    test(`a ringed light the turn has carried under a mouse lying still does not hold the Earth once ${pause}: the turn comes back`, async ({ page }, info) => {
      test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
      test.setTimeout(180000);
      await page.setViewportSize({ width: 1440, height: 900 });
      await open(page);
      const tag = page.locator('[data-earth-tag]');
      await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
      await turning(page);
      await page.waitForTimeout(2500);
      // No pointer has been near the page, so the lines stay with the city the turn chose, and where
      // they end is its ringed light. Its way across the picture is read from two looks, and the
      // parked mouse is put 45 pixels further along it. The test's browser tells a page nothing of
      // a mouse that does not move, so the page is told as a visitor's browser tells it: that
      // something has come under the pointer, each time what lies at the place changes (the
      // label first, which stands where its city is going, then the picture). When the light is
      // within ten pixels of the place the pause comes, from inside the page, so a slow machine
      // is not late for it.
      const met = await page.evaluate(
        ([how]) =>
          new Promise<{ d: number; t: number; city: string } | null>((done) => {
            const path = document.querySelector<SVGPathElement>('[data-tie="official"]')!;
            const tagEl = document.querySelector<HTMLAnchorElement>('[data-earth-tag]')!;
            const end = (): [number, number] | undefined => {
              if (!path.getAttribute('d')) return undefined;
              const q = path.getPointAtLength(path.getTotalLength()).matrixTransform(path.getScreenCTM()!);
              return [q.x, q.y];
            };
            const w = (window as unknown as { ochWatch: Watch }).ochWatch;
            const from = performance.now();
            const first = end();
            const city = tagEl.getAttribute('href') ?? '';
            let place: [number, number] | undefined;
            let under: Element | null = null;
            const tick = (): void => {
              const e = end();
              if (!first || !e || tagEl.getAttribute('href') !== city || performance.now() - from > 20000) return done(null);
              if (!place) {
                const far = Math.hypot(e[0] - first[0], e[1] - first[1]);
                if (far > 12) place = [Math.round(e[0] + ((e[0] - first[0]) / far) * 45), Math.round(e[1] + ((e[1] - first[1]) / far) * 45)];
              }
              if (place) {
                const now = document.elementFromPoint(place[0], place[1]);
                if (now && now !== under) {
                  under = now;
                  now.dispatchEvent(new PointerEvent('pointerover', { pointerType: 'mouse', pointerId: 1, isPrimary: true, clientX: place[0], clientY: place[1], bubbles: true }));
                }
                const d = Math.hypot(e[0] - place[0], e[1] - place[1]);
                if (d < 10) {
                  if (how === 'a key is pressed') {
                    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Shift', bubbles: true }));
                    return done({ d, t: performance.now(), city });
                  }
                  w.hidden = true;
                  document.dispatchEvent(new Event('visibilitychange'));
                  setTimeout(() => {
                    w.hidden = false;
                    document.dispatchEvent(new Event('visibilitychange'));
                    done({ d, t: performance.now(), city });
                  }, 1500);
                  return;
                }
              }
              setTimeout(tick, 30);
            };
            tick();
          }),
        [pause],
      );
      expect(met, 'the turn carried the lines’ ringed light to the parked mouse').not.toBeNull();
      expect(met!.d, 'pixels from the mouse to the ringed light when the pause came').toBeLessThan(10);
      if (pause === 'a key is pressed') await startsAgain(page, met!.t, 'six seconds after the key, with the light the turn brought under the mouse');
      else {
        await expect.poll(() => movedAfter(page, met!.t), { message: 'the turn eases in again when the tab comes back', timeout: 15000 }).not.toBeNull();
        await turning(page);
      }
      expect(new URL(page.url()).pathname).toBe('/');
    });
  }

  // A move counted once the pointer was more than three pixels from where it last counted, and
  // only moves on the first screen were heard. A mouse that went up onto the masthead and came
  // back to the place it had left was at its last counted place again: its coming back was not a move.
  test('a mouse that leaves the first screen for the masthead and comes back to the very place it left has moved: the turn stops for it, and comes back two seconds later', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a mouse can move with no button down; a finger cannot');
    test.setTimeout(120000);
    await open(page, { view: PACIFIC });
    await turning(page);
    const home = (await page.locator('.mast__home').boundingBox())!;
    const [x, y] = [Math.round(home.x + home.width / 2), 100];
    await page.mouse.move(x + 60, y + 60);
    await page.mouse.move(x, y, { steps: 4 });
    expect(await page.evaluate(([px, py]) => Boolean(document.elementFromPoint(px, py)?.closest('[data-earth-canvas]')), [x, y]), 'the place is on the Earth').toBe(true);
    // Up onto the site's name in one go, and there it lies while the turn comes back.
    await page.mouse.move(x, Math.round(home.y + home.height / 2));
    expect(await page.evaluate(([px, py]) => Boolean(document.elementFromPoint(px, py)?.closest('.mast')), [x, Math.round(home.y + home.height / 2)]), 'the mouse is on the masthead').toBe(true);
    await turning(page);
    await page.waitForTimeout(1500);
    // And back down to the very pixel.
    await page.mouse.move(x, y);
    const back = (await read(page)).move;
    await startsAgain(page, back, 'after the mouse came back to where it had been', 2000);
  });

  // The guard on the fixes: what the mouse itself chose still holds through a pause.
  test('a mouse parked on a ringed light goes on holding the Earth through a key and a hidden tab, and a click there still opens that city', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a resting pointer is a mouse');
    test.setTimeout(120000);
    await page.setViewportSize({ width: 1440, height: 900 });
    const at = await scout(page, [2, 2]);
    expect(at.opens, 'a click two pixels from New York’s light opens a city').toBe(true);
    await openParked(page, at.x, at.y, 'over');
    await still(page, 4500, 'with the mouse parked on a ringed light');
    await page.keyboard.press('Shift');
    await still(page, 8000, 'after a key, with the mouse still on its ringed light');
    await hide(page, true);
    await page.waitForTimeout(1500);
    await hide(page, false);
    await still(page, 6000, 'after the tab came back, with the mouse still on its ringed light');
    await page.mouse.down();
    await page.mouse.up();
    await page.waitForURL('**/new-york/', { timeout: 15000 });
  });
});
