import { expect, type Page } from '@playwright/test';

// What the tests of the front door's turning Earth share (turn.spec.ts, and dial.spec.ts for the
// speed dial, the long exposure, first light on the limb and the stars).
//
// The turn is read from the picture itself: each time the globe is drawn it hands the graphics
// card the Earth's rotation (the uniform u_inv in scripts/globe.ts), and the watch below keeps
// every one with its time. The angle between two of them is how far the Earth turned between
// two draws, whatever the window or the machine's speed. The long exposure is read the same way:
// the length every light is drawn out to goes to the graphics card as u_trail (0 for no line at
// all), and first light and the stars as u_dawn and u_stars. Run `npm run build` first.

export const RATE = 360 / 300;
/** `OCH_SLOW=250 npx playwright test tests/turn.spec.ts` runs every test here as a machine that
    wastes that many milliseconds on each frame it draws would: GitHub's draws the globe that slowly, and
    two faults showed only there. */
export const DRAG = Number(process.env.OCH_SLOW) || 0;
/** `OCH_GAP=600 npx playwright test tests/turn.spec.ts` runs every test here as a machine whose draws come
    about that many milliseconds apart while its page thread stays free would: the frame after one that drew
    is put off by 0.6 to 1.4 times that (so no two runs fall the same way), and a frame that draws nothing
    costs nothing, as with `OCH_SLOW`. That is GitHub's kind of slow: it is slow to draw, and quick to answer
    a test's look between two draws. `OCH_SLOW` and a graphics process held back both keep the page thread
    busy for as long as a draw takes, so a look there always comes after a draw, and a test that passes by
    that passes under both. */
export const GAP = Number(process.env.OCH_GAP) || 0;
/** A view of the South Pacific: no city with a page is in sight, so a press on the Earth opens nothing. */
export const PACIFIC = { lat: -58, lon: -130 };

/** `t`: the page's time when the graphics card was handed the rotation. `f`: the time the browser gave the
    frame that drew it, which is the clock the page's own loop counts by: on a machine that draws a few frames a
    second the two can be far apart, and what the loop does is exact by `f` only. */
export type Sample = { t: number; f: number; m: number[] };
/** `lit`: the page's own time when the lights were all on (`live` is when they began; a machine that draws
    a few frames a second takes longer over them). `move`, `first`, `down` and `up`: its time at the last
    pointer move it was sent, at the first since `first` was set to 0, and at the last press and release.
    `held`: its time at the last pointer move it had been sent when that release came (0 with none).
    `mx`: how far across the window the last pointer move it was sent was made, in pixels.
    `key`: its time at the last key it heard, on the dial or anywhere else.
    `scrolled`: its time when the window first scrolled since `scrolled` was set to 0. */
/** `trail`: the length every light was drawn out to at each draw of the globe, as a share of the way
    round the Earth (0 is no line), with its time and its frame's own (`f`, as in `Sample`). `sky`: first light and the stars as last drawn, 0 to 1,
    and how far the stars had drifted, in squares of sky. `arc`: the same length as the point lights were
    last given it, as the sine of its angle. `dial`: each step of the dial as it was chosen, with the page's time.
    `reads`: how many times a drawn-out light's path is read and how wide the picture is in its own pixels,
    each time either changes. `lift`: how far open the drop under the mouse was each time the graphics card was
    told (0 is closed, 1 open), with its time. `asked`: frames the page has asked the browser for. `due`: how many
    of them are still to come (`frames` counts them as they run). `clock`: the time the page's loop has counted,
    in milliseconds: each frame's from the one before, 64 at the most for one (`onFrame` in scripts/core.ts). The
    springs go by that count, so a machine that draws four frames a second takes four times as long over a swing. */
export type Watch = { live: number; lit: number; s: Sample[]; dial: { t: number; to: string }[]; trail: { t: number; f: number; v: number }[]; reads: { t: number; n: number; w: number }[]; lift: { t: number; v: number }[]; sky: { dawn: number; stars: number; x: number; y: number }; arc: number; frames: number; asked: number; due: number; clock: number; draws: number; shift: number; hidden: boolean; move: number; first: number; scrolled: number; down: number; up: number; held: number; mx: number; key: number; ran: Ran[]; pulse: { due: number; t: number; n: number }[] };
/** A callback the browser gave the page for a frame: `f` the time the browser gave the frame, `r` and `e`
    the page's own time as the callback began and ended. A slow machine can begin one long after `f`. */
export type Ran = { f: number; r: number; e: number };
/** `slow`: milliseconds this machine wastes on every frame it draws, to stand in for one that draws a few frames a second.
    `pulse`: with it the watch also keeps, from when the lights begin, every callback the page was given
    for a frame (`Watch.ran`, 1,000 at the most), and `Watch.pulse`: a timer of the watch's own every so
    many milliseconds, with when it was due, when it went off (`t`) and how many frames the page had asked
    for and was still waiting for (`n`). Each is set as the one before goes off, so one due after a timer
    of the page's goes off after it, also on a machine too busy to run either on time: what it finds is
    what the page's timer left. */
export type Opts = { turn?: number; view?: { lat: number; lon: number }; still?: boolean; noWebGL?: boolean; slow?: number; drag?: number; gap?: number; pulse?: number };

/** Before any of the page's script runs: count frames asked for and draws, and keep every rotation drawn. */
export const watch = (page: Page, opts: Opts = {}) =>
  page.addInitScript((o) => {
    const w = window as unknown as { ochTurn?: number; ochView?: { lat: number; lon: number }; ochStill?: boolean; ochWatch: Watch };
    if (o.turn !== undefined) w.ochTurn = o.turn;
    if (o.view) w.ochView = o.view;
    if (o.still) w.ochStill = true;
    const rec: Watch = { live: 0, lit: 0, s: [], dial: [], trail: [], reads: [], lift: [], sky: { dawn: -1, stars: -1, x: 0, y: 0 }, arc: -1, frames: 0, asked: 0, due: 0, clock: 0, draws: 0, shift: 0, hidden: false, move: 0, first: 0, scrolled: 0, down: 0, up: 0, held: 0, mx: NaN, key: 0, ran: [], pulse: [] };
    // Heard before the page's own listeners, so a wait is timed from where it starts.
    addEventListener(
      'pointermove',
      (e) => {
        rec.move = performance.now();
        rec.first ||= rec.move;
        rec.mx = e.clientX;
      },
      { capture: true },
    );
    addEventListener('scroll', () => (rec.scrolled ||= performance.now()), { capture: true });
    addEventListener('pointerdown', () => (rec.down = performance.now()), { capture: true });
    addEventListener(
      'pointerup',
      () => {
        rec.up = performance.now();
        rec.held = rec.move;
      },
      { capture: true },
    );
    addEventListener('keydown', () => (rec.key = performance.now()), { capture: true });
    const slow = o.slow ?? o.drag;
    let fresh = false;
    /** The frame that last ran drew the globe. */
    let drew = false;
    /** The time the browser gave the frame now running. */
    let frameAt = 0;
    w.ochWatch = rec;
    const raf = window.requestAnimationFrame.bind(window);
    const drop = window.cancelAnimationFrame.bind(window);
    // Every frame asked for and still to come: the browser's own number for it once it has been
    // asked of the browser, and the timer putting it off before that (`gap`).
    const coming = new Map<number, { frame?: number; timer?: number }>();
    let ids = 0;
    window.requestAnimationFrame = (cb) => {
      const id = ++ids;
      const go = (): number =>
        raf((t) => {
          coming.delete(id);
          rec.due = coming.size;
          rec.frames++;
          rec.clock += Math.min(64, t - frameAt);
          fresh = true;
          drew = false;
          frameAt = t;
          const ran = o.pulse && rec.live && rec.ran.length < 1000 ? { f: t, r: performance.now(), e: 0 } : undefined;
          if (ran) rec.ran.push(ran);
          cb(t);
          if (ran) ran.e = performance.now();
        });
      coming.set(id, o.gap && drew ? { timer: window.setTimeout(() => coming.set(id, { frame: go() }), o.gap * (0.6 + 0.8 * Math.random())) } : { frame: go() });
      rec.asked++;
      rec.due = coming.size;
      return id;
    };
    window.cancelAnimationFrame = (id) => {
      const was = coming.get(id);
      if (!was) return;
      window.clearTimeout(was.timer);
      if (was.frame !== undefined) drop(was.frame);
      coming.delete(id);
      rec.due = coming.size;
    };
    if (o.pulse) {
      const every = o.pulse;
      // A chain and not an interval: the next is set only as this one goes off, for the first time
      // still to come, so no two are ever waiting and a late one has not jumped a timer due before it.
      const beat = (due: number): void => {
        window.setTimeout(() => {
          const t = performance.now();
          if (rec.live) rec.pulse.push({ due, t, n: coming.size });
          if (rec.pulse.length < 2000) beat(due + every * Math.max(1, Math.ceil((t - due) / every)));
        }, due - performance.now());
      };
      beat(performance.now() + every);
    }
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
          rec.s.push({ t: performance.now(), f: frameAt, m: Array.from(v) });
          if (rec.s.length > 6000) rec.s.splice(0, 2000);
        }
        return put.call(this, at, t, v);
      };
      const one = C.prototype.uniform1f;
      C.prototype.uniform1f = function (at, v) {
        const name = at && names.get(at);
        if (name === 'u_trail') {
          rec.trail.push({ t: performance.now(), f: frameAt, v });
          if (rec.trail.length > 6000) rec.trail.splice(0, 2000);
        } else if (name === 'u_taps') {
          const [was, w] = [rec.reads[rec.reads.length - 1], (this.canvas as HTMLCanvasElement).width];
          if (!was || was.n !== v || was.w !== w) rec.reads.push({ t: performance.now(), n: v, w });
          if (rec.reads.length > 600) rec.reads.splice(0, 200);
        } else if (name === 'u_lift') {
          rec.lift.push({ t: performance.now(), v });
          if (rec.lift.length > 6000) rec.lift.splice(0, 2000);
        } else if (name === 'u_dawn') rec.sky.dawn = v;
        else if (name === 'u_stars') rec.sky.stars = v;
        return one.call(this, at, v);
      };
      const two = C.prototype.uniform2f;
      C.prototype.uniform2f = function (at, x, y) {
        const name = at && names.get(at);
        if (name === 'u_arc') rec.arc = y;
        else if (name === 'u_sky') [rec.sky.x, rec.sky.y] = [x, y];
        return two.call(this, at, x, y);
      };
      const draw = C.prototype.drawArrays;
      C.prototype.drawArrays = function (...a) {
        rec.draws++;
        // A slow machine is slow to draw: a frame that draws nothing costs it nothing.
        if (slow && fresh) for (const until = performance.now() + slow; performance.now() < until; );
        fresh = false;
        drew = true;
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
    // Each step of the dial as it is chosen.
    new MutationObserver((list) => {
      for (const m of list) {
        const el = m.target as Element;
        if (el.matches('[data-earth-dial] [data-speed]') && el.getAttribute('aria-checked') === 'true') rec.dial.push({ t: performance.now(), to: el.getAttribute('data-speed') ?? '' });
      }
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ['aria-checked'] });
    // Layout shifts the visitor did not cause.
    try {
      new PerformanceObserver((list) => {
        for (const e of list.getEntries() as (PerformanceEntry & { value: number; hadRecentInput: boolean })[]) if (!e.hadRecentInput) rec.shift += e.value;
      }).observe({ type: 'layout-shift', buffered: true });
    } catch {}
    // A tab that says it is hidden, for the test of that.
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (rec.hidden ? 'hidden' : 'visible') });
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => rec.hidden });
  }, { ...opts, drag: DRAG, gap: opts.gap ?? GAP });

/** Degrees between two rotations: the turn that takes one to the other, read from its sine so a small turn is not lost in rounding. */
export const angle = (a: number[], b: number[]): number => {
  // r = a times b transposed, both stored by columns.
  const r = (i: number, j: number): number => a[i] * b[j] + a[i + 3] * b[j + 3] + a[i + 6] * b[j + 6];
  const sin = Math.hypot(r(2, 1) - r(1, 2), r(0, 2) - r(2, 0), r(1, 0) - r(0, 1)) / 2;
  const cos = (r(0, 0) + r(1, 1) + r(2, 2) - 1) / 2;
  return (Math.atan2(sin, cos) * 180) / Math.PI;
};

export const read = (page: Page): Promise<Watch & { now: number }> => page.evaluate(() => ({ ...(window as unknown as { ochWatch: Watch }).ochWatch, now: performance.now() }));
export const now = (page: Page): Promise<number> => page.evaluate(() => performance.now());
/** The rotation on the screen at a time: the last one drawn at or before it. */
export const at = (s: Sample[], t: number): number[] | undefined => {
  let hit: number[] | undefined;
  for (const x of s) {
    if (x.t > t) break;
    hit = x.m;
  }
  return hit ?? s[0]?.m;
};
/** Degrees the Earth has turned since a time. */
export const turnedSince = async (page: Page, t: number): Promise<number> => {
  const w = await read(page);
  const from = at(w.s, t);
  const to = w.s[w.s.length - 1]?.m;
  return from && to ? angle(from, to) : 0;
};
/** Degrees the Earth has turned through since a time, summed from draw to draw, so that more than half a turn still counts whole. */
export const turnedThrough = async (page: Page, t: number): Promise<number> => {
  const s = (await read(page)).s.filter((x) => x.t > t);
  return s.slice(1).reduce((sum, x, i) => sum + angle(s[i].m, x.m), 0);
};
/** How long after a time the Earth first moved, in milliseconds, or null if it has not. */
export const movedAfter = async (page: Page, t: number): Promise<number | null> => {
  const w = await read(page);
  const from = at(w.s, t);
  if (!from) return null;
  for (const x of w.s) if (x.t > t && angle(from, x.m) > 0.002) return x.t - t;
  return null;
};

/** Where the lines end once they have stopped moving: their end has kept within 0.2 px of one place all
    through half a second of the page's own count of time (`clock`), or the page has gone to rest, which
    it does only with the lines at their city (`asleep`'s rule). It used to be two looks half a second
    apart that agreed, and two looks say nothing of the time between them. On a machine that draws no
    frame in the half second they agree in the middle of a step: on GitHub one took the lines' end 5.6 px
    short of where an arrow key was bringing it. And to a city a short step away the lines swing out a
    few pixels and come back to within half a pixel of where they set off: a look as they leave and one
    as they return agree, with the last half pixel still to come. So every place the page writes for the
    lines' end is looked at, as it is written, and the half second is the page's own, by which a slow
    machine is given as many frames to show a move as a fast one. It does not wait for the page to
    sleep, which with a mouse on the Earth is the drop's business and takes far longer than the lines do.
    The end is also looked at twenty times a second, written or not, and a page that asks for no frames
    is at rest only if the end has kept its place for those 0.7 seconds too: the page moves its lines
    in its frames and nowhere else, but a page at fault might not, and the two looks this replaced would
    have seen lines moved by a timer, or carried off with the picture's box by a scroll or a style
    (break pass, 30 December 2026: shaken a pixel to and fro by a timer, with the page asleep, the lines
    were given as at rest in 0.7 seconds). */
export const settledEnd = async (page: Page, timeout = 30000): Promise<number[]> => {
  let a = [NaN, NaN];
  await expect
    .poll(
      async () => {
        const kept = await page.locator('[data-tie="official"]').evaluate(
          (p: SVGPathElement) =>
            new Promise<{ end: number[]; strayed: number } | null>((done) => {
              const w = (window as unknown as { ochWatch: Watch }).ochWatch;
              // As `end` reads it.
              const at = (): number[] => {
                if (!p.getAttribute('d')) return [NaN, NaN];
                const q = p.getPointAtLength(p.getTotalLength()).matrixTransform(p.getScreenCTM()!);
                return [q.x, q.y];
              };
              const start = performance.now();
              // The place the end is keeping to, the page's count and the clock's time when it took it, and the farthest it has been from it since.
              let [place, from, since, strayed] = [at(), w.clock, start, 0];
              let [asks, quiet] = [w.asked, start];
              const seen = (): void => {
                const here = at();
                const far = Math.hypot(here[0] - place[0], here[1] - place[1]);
                // Anywhere else, or nowhere (no lines), and the half second starts again from there.
                if (far < 0.2) strayed = Math.max(strayed, far);
                else [place, from, since, strayed] = [here, w.clock, performance.now(), 0];
              };
              const written = new MutationObserver(seen);
              written.observe(p, { attributes: true, attributeFilter: ['d'] });
              const look = window.setInterval(() => {
                // Looked at here too: what moves the end without writing it is not seen as it is written.
                seen();
                const now = performance.now();
                if (w.asked !== asks || w.due) [asks, quiet] = [w.asked, now];
                // At rest by the page's own count of time, or with the page asleep and the end where it was all the while.
                const ok = w.clock - from >= 500 || now - Math.max(quiet, since) >= 700;
                if (!ok && now - start < 20000) return;
                window.clearInterval(look);
                written.disconnect();
                // Neither in twenty seconds: the lines have not stopped, or the machine all but has.
                done(ok ? { end: at(), strayed } : null);
              }, 50);
            }),
        );
        if (kept) a = kept.end;
        return kept && !Number.isNaN(kept.end[0]) ? kept.strayed : Infinity;
      },
      { message: 'pixels the lines’ end strayed from one place through half a second of the page’s own time', timeout },
    )
    .toBeLessThan(0.2);
  return a;
};
/** Degrees a second over a run of draws, from the first to the last by their own times. */
export const speed = (steps: Sample[]): number => {
  const [a, b] = [steps[0], steps[steps.length - 1]];
  return a && b && b.t > a.t ? angle(a.m, b.m) / ((b.t - a.t) / 1000) : 0;
};
/** The share of its speed the turn has `s` seconds after it set off: it eases up to speed over three
    seconds (TURN_EASE in scripts/front.ts), gently at first and at the last. */
export const eased = (s: number): number => {
  const x = Math.min(1, Math.max(0, s / 3));
  return x * x * (3 - 2 * x);
};
/** How many seconds after it set off a turn drawn without a break has covered `deg` degrees: the
    ease's own sum, turned round. A machine that draws seldom has covered them sooner (each of its
    frames goes at the speed the ease has reached by the frame's end), so on any machine this is
    the furthest into its ease the turn can be. */
export const easedBy = (deg: number, rate: number): number => {
  let [lo, hi] = [0, 1];
  for (let i = 0; i < 40; i++) {
    const x = (lo + hi) / 2;
    if (rate * 3 * (x ** 3 - x ** 4 / 2) < deg) lo = x;
    else hi = x;
  }
  return 3 * hi;
};
/** Degrees a run of draws should cover at `rate`: by the clock, with half a second at most counted for one frame. */
export const due = (steps: Sample[], rate: number): number => steps.slice(1).reduce((sum, x, i) => sum + (rate * Math.min(500, x.t - steps[i].t)) / 1000, 0);
/** Degrees a run of draws did cover, over what was due: 1 is one turn in five minutes by the clock. */
export const kept = (steps: Sample[], rate: number): number => (steps.length > 1 ? angle(steps[0].m, steps[steps.length - 1].m) / due(steps, rate) : 0);
/** Every draw moved the Earth on, by no more than its share of the time since the one before (half a second's worth at most). */
export const smooth = (steps: Sample[], rate: number): void => {
  for (let i = 1; i < steps.length; i++) {
    const step = angle(steps[i - 1].m, steps[i].m);
    const ms = Math.min(500, steps[i].t - steps[i - 1].t + 30);
    expect(step, 'degrees between two draws').toBeGreaterThan(0);
    expect(step, `degrees between two draws ${(steps[i].t - steps[i - 1].t).toFixed(0)} ms apart`).toBeLessThanOrEqual(((rate * ms) / 1000) * 1.1);
  }
};

/** The draws of a turn at speed, for `kept` and `smooth`: from the first by which the page has counted
    `after` ms of turning since the draw at `start`, through two seconds by the clock, and on to the third
    draw where the two seconds held fewer. The page counts half a second at the most for one frame, so a
    machine that stalls is longer over its ease than the clock says, and can draw less than twice in two
    seconds: 3.6 s after the start by the clock it may still be easing, with one draw to show for it.
    On a machine that keeps up these are the draws of the two seconds from `after` ms after the start.
    Undefined until the record holds them all. */
export const atSpeed = <T extends Pick<Sample, 't' | 'f'>>(s: T[], start: number, after = 3600): T[] | undefined => {
  let k = s.findIndex((x) => x.t >= start);
  if (k < 0) return undefined;
  for (let counted = 0; counted < after; counted += Math.min(500, s[k].f - s[k - 1].f)) if (++k >= s.length) return undefined;
  const steps = s.slice(k).filter((x, i) => i < 3 || x.t <= s[k].t + 2000);
  return steps.length >= 3 && s[s.length - 1].t > s[k].t + 2000 ? steps : undefined;
};
/** When each draw was made and when its frame began: all that a wait for draws needs to ask of the page. */
export const drawTimes = (page: Page): Promise<Pick<Sample, 't' | 'f'>[]> =>
  page.evaluate(() => (window as unknown as { ochWatch: Watch }).ochWatch.s.map((x) => ({ t: x.t, f: x.f })));
/** Lets a turn that first showed at `start` run for six seconds, and until it has been two seconds at
    speed (a machine that stalls is longer coming up to it: `atSpeed`). It asks the page its time, and
    then only when each draw was made: `read` fetches the whole record, the rotation of every draw with
    it, and the page's thread is held while that is put together. (As first built, on 31 December 2026,
    this wait read the whole record at every look, while the draws it waited for were being made. In a
    quick window with six browsers at work on four processors that put a draw late in its frame often
    enough for `smooth` to fail the page as it is in 8 runs of 48. The test as it stood before, which
    asked the time alone until the six seconds were up, passed 60 of 60.) */
export const ranAtSpeed = async (page: Page, start: number): Promise<void> => {
  await expect.poll(async () => (await now(page)) - start, { message: 'milliseconds since the turn first showed', timeout: 30000 }).toBeGreaterThan(6000);
  await expect.poll(async () => atSpeed(await drawTimes(page), start) !== undefined, { message: 'two seconds of draws at speed are in the record', timeout: 60000 }).toBe(true);
};

/** The frames the browser made, one for each: a page can be given several callbacks in one. */
export const framesOf = (ran: Ran[]): Ran[] => {
  const out: Ran[] = [];
  for (const x of ran) {
    const last = out[out.length - 1];
    if (last?.f === x.f) last.e = Math.max(last.e, x.e);
    else out.push({ ...x });
  }
  return out;
};
/** How the front door kept its own times as it opened, read off the frames the page was given (`open`
    with `pulse`), so that the page is timed and not the machine. The page's rule (scripts/front.ts): the
    lights are all on in the first frame to begin `lights` ms after they began; the view is held `hold` ms
    more by the clock; a timer then wakes the page if it has gone to sleep, and every frame from the first
    to run steps the turn, which eases in over three seconds. A machine that draws a few frames a second
    is seconds longer over this by the clock (a first frame of the lights has taken five) and keeps every
    part of it. Each of the seven is a count, and the page's rule is some for `waiting` and none for the rest:

    `dark`: frames that began once the lights were due all on, before the frame that showed them so.
    `soon`: frames that began 50 ms or more before the lights were due all on, from the frame that showed
    them so. (The watch notes the lights' beginning a moment after the page does, in the same task: 50 ms
    is far more than that moment has been seen to take.)
    `early`: draws before the hold was up in which the Earth had stirred from the view it opened on, by
    0.00005 degrees: half the turn's first step where frames come 64 ms or more apart, and 0.07 s of the
    turn where they come quicker.
    `waiting`: frames the page had asked for and was still waiting for 0.3 s after its hold was over, at
    the first of the watch's own timers due then: none is a page asleep with its hold over.
    `still`: frames that began 0.35 s or more after the first to run with the hold over, before the frame
    that showed the Earth moved. The ease has turned the Earth 0.005 degrees by 0.35 s in, however the
    frames fall, and the tests see 0.002.
    `ahead` and `behind`: draws that show the Earth turned further than its ease allows by that frame, or
    less than it gives, with a twentieth to spare either way and 0.00005 degrees. The ease is run here
    as the page runs it, over the same frames: each frame counts its time since the one before, half a
    second at the most, at the speed the ease has reached by the frame's end, and the turn's first frame
    counts what the page's loop gives it, 64 ms at the most. Which frame was the first is known to within
    one where a frame fell as the hold ended, so it is run twice. The most: from the first frame that can
    have had the hold over (it ended after the hold counted from `lit`), with 64 ms for that frame. The
    least: from the first frame that must have (it began 50 ms after the hold counted from the end of
    the lights' last frame), with 64 ms taken off: a page woken by its timer counts its first frame from
    when it woke, and the browser's time for that frame can be earlier (2 to 16 ms were seen). Between
    them lie a tenth of a second of the ease and at most one frame. Every draw whose frame is in the
    record is held to both, through the ease and on at speed: a jump as the turn sets off is ahead, an
    ease too quick is ahead, one too slow is behind, and so is a turn that stands still on its way up.
    (Until the break pass of 31 December 2026 the ease was held from above only, and from the turn's
    first showing, so a jump before that and an ease of six seconds passed.) */
export const opening = (w: Watch, lights = 1500, hold = 1200, rate = RATE): { dark: number; soon: number; early: number; waiting: number; still: number; ahead: number; behind: number } => {
  const frames = framesOf(w.ran);
  // By the end of this frame the lights are on and the hold has begun, on any machine. `lit` can be a
  // frame sooner: `--lit` reads 1 from half a millisecond before the lights' time is up. So the hold is
  // timed from `lit` where it must last, and from this frame's end where it must be over.
  const full = frames.find((x) => x.f >= w.live + lights);
  const shown = [...frames].reverse().find((x) => x.r <= w.lit);
  const from = at(w.s, w.live);
  const moved = from && w.s.find((x) => x.t > w.live && angle(from, x.m) > 0.002);
  if (!from || !full || !shown || !moved) throw new Error(`the opening is not all in the record: ${frames.length} frames, lights on at ${w.lit.toFixed(0)}, ${moved ? 'a' : 'no'} turn seen`);
  const over = full.e + hold;
  const beat = w.pulse.find((x) => x.due >= over + 300);
  const off = frames.find((x) => x.r >= over + 50);
  if (!beat || !off) throw new Error(`the record stops before the hold was over: ${frames.length} frames, ${w.pulse.length} of the watch's timers`);
  // Degrees the page's ease has turned the Earth by the end of each frame from the one at `i`, by the
  // frame's own time, with `first` seconds counted for that one.
  const run = (i: number, first: number): Map<number, number> => {
    const out = new Map<number, number>();
    let [spin, deg] = [0, 0];
    for (let k = i; k >= 0 && k < frames.length; k++) {
      const step = k === i ? first : Math.min(0.5, (frames[k].f - frames[k - 1].f) / 1000);
      spin += step;
      deg += rate * eased(spin) * step;
      out.set(frames[k].f, deg);
    }
    return out;
  };
  const most = run(frames.findIndex((x) => x.e >= w.lit + hold), 0.064);
  const least = run(frames.indexOf(off), -0.064);
  const drawn = w.s.filter((x) => x.t > w.live).map((x) => ({ f: x.f, deg: angle(from, x.m) }));
  return {
    dark: frames.filter((x) => x.f >= w.live + lights && x.f < shown.f).length,
    soon: frames.filter((x) => x.f >= shown.f && x.f < w.live + lights - 50).length,
    early: w.s.filter((x) => x.t > w.live && x.t < w.lit + hold && angle(from, x.m) > 0.00005).length,
    waiting: beat.n,
    still: frames.filter((x) => x.f >= off.f + 350 && x.f < moved.f).length,
    ahead: drawn.filter((x) => most.has(x.f) && x.deg > most.get(x.f)! * 1.05 + 0.00005).length,
    behind: drawn.filter((x) => least.has(x.f) && x.deg < least.get(x.f)! * 0.95 - 0.00005).length,
  };
};

export const open = async (page: Page, opts: Opts = {}): Promise<void> => {
  await watch(page, opts);
  await page.goto('/', { waitUntil: 'networkidle' });
  if (!opts.noWebGL) await expect(page.locator('[data-earth]')).toHaveClass(/is-live/, { timeout: 30000 });
};
/** Waits until the Earth is turning by itself. */
export const turning = (page: Page, timeout = 25000): Promise<void> =>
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
export const still = async (page: Page, ms: number, why: string): Promise<void> => {
  const t = await now(page);
  await page.waitForTimeout(ms);
  expect(await turnedSince(page, t), `${why}: degrees turned in ${ms} ms`).toBe(0);
};
/** After a hold ends at `t`, the Earth stays still and sets off again about six seconds later:
    or about two, after a mouse that was only moved (`wait`). `by.moved` reads the first move another
    way, and `by.least` is the least wait allowed where `t` is exact (see below). */
export const startsAgain = async (page: Page, t: number, why: string, wait = 6000, by: { moved?: typeof movedAfter; least?: number } = {}): Promise<void> => {
  const moved = by.moved ?? movedAfter;
  await expect.poll(() => moved(page, t), { message: `${why}: the turn starts again`, timeout: 20000 }).not.toBeNull();
  const after = (await moved(page, t))!;
  // The wait, and a little more for the first of the turn to show. A slow machine adds to it,
  // and is slow to tell the test the time the hold ended, which takes up to half a second off.
  // The two seconds are timed from the page's own note of the last move, and their most is
  // under the six seconds' least, so neither wait can pass for the other.
  expect(after, `${why}: milliseconds before it moved again`).toBeGreaterThanOrEqual(by.least ?? wait - 700);
  expect(after, `${why}: milliseconds before it moved again`).toBeLessThanOrEqual(wait === 6000 ? 9500 : wait + 2800);
};
/** With a hand holding the Earth, its last move made to `x` px across the window: waits until the
    page has heard that move, until `ms` have gone by since, so that the Earth is put down and not
    thrown, and until the page has drawn the Earth since, so that where the hand left it is on the
    record before it lets go (`leftAt`). All three by the page's own account: a busy machine can
    hand the page a move a third of a second after the test sent it, and a hold counted from the
    sending is then shorter than it looks. The page draws at its next frame after a move, so the
    draw comes on a machine of any speed. */
export const drawnSinceMove = (page: Page, x: number, ms = 300): Promise<void> =>
  expect
    .poll(
      () =>
        page.evaluate(
          ([x, ms]) => {
            const w = (window as unknown as { ochWatch: Watch }).ochWatch;
            const last = w.s[w.s.length - 1];
            return Math.abs(w.mx - x) < 1 && performance.now() - w.move >= ms && !!last && last.t > w.move;
          },
          [x, ms],
        ),
      { message: 'the hand’s last move heard, held for 0.3 s, and the Earth drawn since', timeout: 20000, intervals: [50] },
    )
    .toBe(true);
/** Where a hand that let go at `t` left the Earth, its last move having been heard at `held`. The
    page moves the Earth as each move is heard, so a draw after the last move has the whole of the
    drag in it: the last such draw before the hand let go is where it left the Earth, and any draw
    after `t` that differs from it is the Earth's own doing. A slow machine can draw nothing between
    the hand's last move and its release: then the first draw after `t` shows the last of the drag
    and is the hand's, and with none after it either, the last one before. (Until the break pass of
    30 December 2026 the first draw after `t` was the hand's on any machine, and an Earth that
    jumped half a degree as it was let go passed, as it had with `still`.) */
export const leftAt = (s: Sample[], t: number, held: number): number[] | undefined => {
  let hit: number[] | undefined;
  for (const x of s) {
    if (x.t > t) break;
    if (x.t > held) hit = x.m;
  }
  return hit ?? s.find((x) => x.t > t)?.m ?? at(s, t);
};
/** The most the Earth strayed, in degrees, from where a hand left it at `t`, in any draw of the `ms` after. */
export const strayedFrom = (s: Sample[], t: number, held: number, ms: number): number => {
  const from = leftAt(s, t, held);
  return from ? s.reduce((most, x) => (x.t > t && x.t <= t + ms ? Math.max(most, angle(from, x.m)) : most), 0) : 0;
};
/** How long after a hand let go at `t` the Earth first moved from where the hand left it, in milliseconds, or null if it has not. */
export const movedFrom = (s: Sample[], t: number, held: number): number | null => {
  const from = leftAt(s, t, held);
  if (!from) return null;
  for (const x of s) if (x.t > t && angle(from, x.m) > 0.002) return x.t - t;
  return null;
};
/** `strayedFrom`, read off the page's own record by the page's own times once the `ms` are over, so
    a test that is slow to look sees the same `ms` as a quick one. `still` looks from when the test
    gets round to it until its answer comes, and on a slow machine that reaches past the six seconds
    and into the turn. `t` is the page's own time at its last release (`up` in the watch): for any
    other time the hand's last move is not known, and the first draw after `t` is taken for the hand's. */
export const strayedAfterRelease = async (page: Page, t: number, ms: number): Promise<number> => {
  const left = t + ms - (await now(page));
  if (left > 0) await page.waitForTimeout(left + 50);
  const { s, up, held } = await read(page);
  return strayedFrom(s, t, t === up ? held : t, ms);
};
/** `movedFrom` for the page's last release (`t` as above): `movedAfter`, with the hand's own last draw left out. */
export const movedAfterRelease = async (page: Page, t: number): Promise<number | null> => {
  const { s, up, held } = await read(page);
  return movedFrom(s, t, t === up ? held : t);
};
/** Waits until the page has asked for no frame for 0.7 s and none it asked for is still to come: whatever
    was settling has settled, on a machine of any speed. Counted as the page asks, not as the frames run:
    a machine can go longer than that between two frames with the page nowhere near rest. */
export const asleep = (page: Page, timeout = 40000): Promise<void> =>
  expect
    .poll(
      () =>
        page.evaluate(
          () =>
            new Promise<number>((done) => {
              const w = (window as unknown as { ochWatch: Watch }).ochWatch;
              const was = w.asked;
              setTimeout(() => done(w.asked - was + w.due), 700);
            }),
        ),
      { message: 'frames asked for in 0.7 s, and frames still to come', timeout },
    )
    .toBe(0);
/** Brings the mouse to rest on the city's label and says where. The Earth may still be turning
    when the label is read, and a slow machine is slow to say where it stands, so the mouse goes
    straight to the label's middle, with no light passed on the way, until it is found lying on it. */
export const ontoLabel = async (page: Page): Promise<[number, number]> => {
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
/** Brings the mouse to rest on the nearest-city button, which ends the instruction over a view
    with no page, and says where. The Earth may be turning while the button is looked for, and the
    turn takes the button away the moment a city comes into view: a mouse sent to where it stood
    then comes to lie on the Earth, and a machine that is slow to say where the button stands
    loses that race now and then (GitHub's did, once, with the Earth at twelve degrees a second).
    So the mouse is sent again each time the button is there, until it is found lying on it. Each
    try ends in a move the page counts as one, from five pixels off: what the turn brings under a
    mouse lying still is not the mouse's choice and holds nothing, the button no more than a city. */
export const ontoNearest = async (page: Page, timeout = 40000): Promise<[number, number]> => {
  const button = page.locator('[data-earth-nearest]');
  let at: [number, number] = [0, 0];
  await expect
    .poll(
      async () => {
        const seat = await button.evaluate((el) => {
          const r = el.getBoundingClientRect();
          return el.closest('[data-earth]')!.classList.contains('is-empty') && r.width > 12 ? ([Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)] as [number, number]) : null;
        });
        if (!seat) return false;
        at = seat;
        await page.mouse.move(at[0] - 5, at[1]);
        await page.mouse.move(at[0], at[1]);
        return page.evaluate(([x, y]) => Boolean(document.elementFromPoint(x, y)?.closest('[data-earth-nearest]')), at);
      },
      { message: 'the mouse lies on the nearest-city button', timeout },
    )
    .toBe(true);
  return at;
};
/** Puts a mouse down `dx` pixels to the right of the city's label, on its row, with the Earth
    held at Still on its dial, and says where: the turn, let go, carries the label to it. A mouse
    that comes to rest on an Earth at rest has a place of its own, and the page answers it: the
    drop takes the light nearest it, and the lines and the label may leave for that light's city.
    So the label is read again once all of that has settled, and if it has gone elsewhere the
    mouse is put beside it where it stands now. Undefined when four tries found no label that
    stayed: the caller tries another distance. (Before the dial the tests put the mouse down
    half a second after the switch had stopped the Earth dead, which on this page was before the
    lights were all on and the drop awake: they passed by being early.) */
export const beside = async (page: Page, dx: number): Promise<[number, number] | undefined> => {
  const tag = page.locator('[data-earth-tag]');
  const seat = async (): Promise<{ x: number; y: number; width: number; height: number; href: string | null }> => ({ ...(await tag.boundingBox())!, href: await tag.getAttribute('href') });
  await gear(page, 'still');
  for (let n = 0; n < 4; n++) {
    await settledEnd(page);
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    const was = await seat();
    const [x, y] = [Math.round(was.x + was.width + dx), Math.round(was.y + was.height / 2)];
    await page.mouse.move(x - 3, y - 90);
    await page.mouse.move(x, y, { steps: 3 });
    await page.waitForTimeout(400);
    await settledEnd(page);
    if (!(await tag.evaluate((el) => el.classList.contains('is-on')))) continue;
    const is = await seat();
    if (is.href === was.href && Math.abs(is.x - was.x) < 1 && Math.abs(is.y - was.y) < 1) return [x, y];
  }
  return undefined;
};
/** For the page itself to run, once the Earth has been let go with a mouse lying still at a
    place: does the label come under it (and under the pixel beside it, `wide`, for a mouse that
    trembles)? False after twelve seconds, or after four if the Earth has not turned at all: then
    the mouse lies on a ringed light and holds it, and another place is tried. */
export const labelComes = ([px, py, wide]: number[]): Promise<boolean> =>
  new Promise<boolean>((done) => {
    const w = (window as unknown as { ochWatch: Watch }).ochWatch;
    const from = performance.now();
    const drawn = (): string => w.s[w.s.length - 1]?.m.join() ?? '';
    const first = drawn();
    const on = (x: number): boolean => Boolean(document.elementFromPoint(x, py)?.closest('[data-earth-tag]'));
    const look = (): void => {
      const t = performance.now() - from;
      if (on(px) && (!wide || on(px + wide))) done(true);
      else if (t > 12000 || (t > 4000 && drawn() === first)) done(false);
      else setTimeout(look, 50);
    };
    look();
  });
export const end = (page: Page): Promise<number[]> =>
  page.locator('[data-tie="official"]').evaluate((p: SVGPathElement) => {
    if (!p.getAttribute('d')) return [NaN, NaN];
    const q = p.getPointAtLength(p.getTotalLength()).matrixTransform(p.getScreenCTM()!);
    return [q.x, q.y];
  });

export type Scouted = { x: number; y: number; opens: boolean; note: string };
/** Where a place `by` pixels from New York's light lies as the page opens in this window, read
    from a page of its own with the Earth held still. `opens`: a click there would open a city by
    the ringed lights' own targets (a press and its release in one breath, before the page has
    heard of any pointer, so the drop has chosen nothing). `note`: what the drop's note says once
    the pointer is there ("Toronto. No page yet" beside an unringed light). */
export const scout = async (page: Page, by: readonly [number, number]): Promise<Scouted> => {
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
export const openParked = async (page: Page, x: number, y: number, told: 'a move' | 'over' = 'a move', opts: Opts = {}): Promise<void> => {
  // The mouse comes to rest on the page before, as a visitor's does on the link or the tab they
  // came by. (Parked on an empty tab instead, the test's browser sends the new page a move at the
  // window's corner, which no mouse made.)
  await watch(page, opts);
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

export type Step = 'still' | 'slow' | 'fast';
const STEPS: Step[] = ['still', 'slow', 'fast'];
/** The step of the dial that is chosen. */
export const chosen = (page: Page): Promise<Step> => page.locator('[data-earth-dial] [aria-checked="true"]').getAttribute('data-speed') as Promise<Step>;
/** Sets the Earth's speed on its dial by keyboard, as a visitor would: focus on the step chosen,
    then the arrow keys. The dial is the turn's own control, so nothing done on it stops the Earth
    the way a key anywhere else does, and the Earth takes about a second to reach its new speed.
    Set to Still, this waits that second out by the page's own clock: the Earth is at rest when
    it returns, on a machine of any speed. (Two looks at the lines half a second apart agree on a
    machine that drew nothing between them, with the Earth still slowing: a mouse put down then
    is put down on an Earth that is turning.) */
export const gear = async (page: Page, to: Step): Promise<void> => {
  const from = STEPS.indexOf(await chosen(page));
  await page.locator('[data-earth-dial] [aria-checked="true"]').focus();
  const by = STEPS.indexOf(to) - from;
  for (let i = 0; i < Math.abs(by); i++) await page.keyboard.press(by > 0 ? 'ArrowRight' : 'ArrowLeft');
  await expect(page.locator(`[data-earth-dial] [data-speed="${to}"]`)).toHaveAttribute('aria-checked', 'true');
  if (to !== 'still' || !by) return;
  const at = (await read(page)).dial.filter((d) => d.to === 'still').pop()?.t ?? (await now(page));
  await expect.poll(() => now(page), { message: 'the page’s clock, a second and a little after Still was chosen', timeout: 30000 }).toBeGreaterThan(at + 1150);
};
/** The length the lights were drawn out to in every draw since a time: the longest, the last, and how many draws. */
export const trailSince = async (page: Page, t: number): Promise<{ most: number; last: number; draws: number }> => {
  const w = await read(page);
  const seen = w.trail.filter((x) => x.t > t);
  return { most: Math.max(0, ...seen.map((x) => x.v)), last: seen[seen.length - 1]?.v ?? 0, draws: seen.length };
};
