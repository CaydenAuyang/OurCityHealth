// The front door: the night globe, the three lines that run from the key of voices to a city,
// the drop of liquid under the pointer, finding a city by name, and the fall into a city's
// light. Two things move by themselves: the lights coming on, once, and after them the Earth,
// which turns slowly until the visitor does anything and gives way at once (Cayden's exception
// of 14 December 2026 to "nothing moves unless the visitor moves it"; DESIGN.md sections 19 and 20).
// A mouse left lying on the globe is not the visitor doing anything: the Earth turns under it.
// The visitor sets how fast it turns on a dial of three steps, Still, Slow and Fast. At Fast the
// picture is a long exposure: every light is drawn out into a line along the way it travels
// (Cayden, 15 December 2026).
import { sound } from './audio';
import { Spring, afterPaint, base, clamp, ease, finePointer, lerp, onFrame, pageUrl, reduced, tween } from './core';
import { NEAR, loadPlaces, match, nearestPage, type PageRef, type Place } from './find';
import { GLOW, LIGHT } from './arrive-light';
import STILL from '../config/still.json';
import { DIST, Globe, aim, cast, cross, geo, homeCamera, place, project, projectPoint, unit, unturn, type Camera, type Seen, type Vec3, type View } from './globe';

/** A dense part of the Earth to open on: the visitor's own where the device's time zone names it,
    otherwise Europe to Asia. The time zone is read on the device and goes nowhere. */
function region(): { lat: number; lon: number } {
  let zone = '';
  let east = 0;
  try {
    zone = Intl.DateTimeFormat().resolvedOptions().timeZone ?? '';
    const year = new Date().getFullYear();
    // Hours east of Greenwich in standard time.
    east = -Math.max(new Date(year, 0, 1).getTimezoneOffset(), new Date(year, 6, 1).getTimezoneOffset()) / 60;
  } catch {}
  const lon = east * 15;
  const area = zone.split('/')[0];
  if (area === 'America') {
    const south = /Sao_Paulo|Argentina|Buenos_Aires|Santiago|Montevideo|Asuncion|La_Paz|Lima|Bogota|Guayaquil|Caracas|Bahia|Fortaleza|Recife|Belem|Manaus|Cuiaba|Campo_Grande|Araguaina|Maceio|Santarem|Porto_Velho|Boa_Vista|Rio_Branco|Noronha|Cordoba|Punta_Arenas|Cayenne|Paramaribo|Guyana/;
    return south.test(zone) ? { lat: -22, lon: clamp(lon, -62, -46) } : { lat: 38, lon: clamp(lon, -106, -80) };
  }
  if (area === 'Europe' || area === 'Atlantic' || area === 'Arctic') return { lat: 48, lon: clamp(lon, 2, 24) };
  if (area === 'Africa') return { lat: 14, lon: clamp(lon, 4, 32) };
  if (area === 'Asia') {
    const at = clamp(lon, 48, 126);
    return { lat: at < 62 ? 30 : at < 97 ? 22 : 33, lon: at };
  }
  if (area === 'Indian') return { lat: 18, lon: 76 };
  if (area === 'Australia') return { lat: -30, lon: clamp(lon, 134, 150) };
  if (area === 'Pacific') return east >= 10 ? { lat: -34, lon: 156 } : { lat: 20, lon: clamp(lon, -160, -120) };
  return { lat: 28, lon: 96 };
}

/** The city the page opens on, chosen on purpose and never by nearness alone: of the pages that carry
    the most voices, the one nearest the visitor's part of the world. Where every page carries the
    same, the largest city in that part of the world, or failing that the nearest. */
function pickHome(lights: Place[], pages: PageRef[], from: { lat: number; lon: number }): Place | undefined {
  const paged = lights.filter((l) => l.page >= 0);
  if (!paged.length) return undefined;
  const a = geo(from.lat, from.lon);
  const far = (l: Place): number => {
    const b = geo(l.lat, l.lon);
    return Math.acos(clamp(a[0] * b[0] + a[1] * b[1] + a[2] * b[2], -1, 1));
  };
  const voices = (l: Place): number => pages[l.page]?.voices ?? 1;
  const most = Math.max(...paged.map(voices));
  const full = paged.filter((l) => voices(l) === most);
  if (full.length === paged.length) {
    const near = paged.filter((l) => far(l) < 0.52);
    if (near.length) return near.reduce((x, y) => (y.size > x.size ? y : x));
  }
  return full.reduce((x, y) => (far(y) < far(x) ? y : x));
}

const el = document.querySelector<HTMLElement>('[data-earth]');
const canvas = el?.querySelector<HTMLCanvasElement>('[data-earth-canvas]');
// The globe starts once the page has been painted, so the first view never waits for it.
const begin = (): void => {
  if (!el || !canvas) return;
  const host: HTMLElement = el;
  const globe = new Globe(canvas);
  // No WebGL: the still picture is brought into the page now. Where the canvas runs it is never fetched.
  if (!globe.ok) {
    const kept = host.querySelector<HTMLTemplateElement>('template[data-earth-still]');
    if (kept) {
      // The copy names its files in data attributes, so no browser's look-ahead fetches a picture
      // that is never shown (Firefox did). They become real addresses here, the source first.
      const copy = kept.content.cloneNode(true) as DocumentFragment;
      copy.querySelectorAll<HTMLSourceElement>('source[data-srcset]').forEach((s) => (s.srcset = s.dataset.srcset ?? ''));
      copy.querySelectorAll<HTMLImageElement>('img[data-src]').forEach((i) => (i.src = i.dataset.src ?? ''));
      host.prepend(copy);
    }
  }
  const still = reduced();
  const q = <T extends Element>(s: string): T => host.querySelector<T>(s)!;
  const VOICES = ['official', 'news', 'search'];
  const globeEl = q<HTMLElement>('[data-earth-globe]');
  const tag = q<HTMLAnchorElement>('[data-earth-tag]');
  const tagName = q<HTMLElement>('[data-earth-tag-name]');
  const tagWhere = q<HTMLElement>('[data-earth-tag-where]');
  const note = q<HTMLElement>('[data-earth-note]');
  const form = q<HTMLFormElement>('[data-earth-find]');
  const input = q<HTMLInputElement>('#earth-find');
  const hits = q<HTMLElement>('[data-earth-hits]');
  const hint = q<HTMLElement>('[data-earth-hint]');
  const fieldRow = q<HTMLElement>('.earth__in--find');
  const nearest = q<HTMLButtonElement>('[data-earth-nearest]');
  const dial = q<HTMLElement>('[data-earth-dial]');
  const steps = [...dial.querySelectorAll<HTMLButtonElement>('[data-speed]')];
  const status = q<HTMLElement>('[data-earth-status]');
  const ties = VOICES.map((v) => q<SVGPathElement>(`[data-tie="${v}"]`));
  const lineEls = VOICES.map((v) => q<HTMLElement>(`[data-earth-line="${v}"]`));
  // Each voice in the key ends in a short sample of its line. The drawing carries that line on from its end.
  const swatches = lineEls.map((s) => s.querySelector<SVGSVGElement>('.earth__swatch')!);

  let lights: Place[] = [];
  let pages: PageRef[] = [];
  let w = 0;
  let h = 0;
  const open = region();
  const view: View = { lat: open.lat - 28, lon: open.lon };
  let home: Camera = homeCamera(0, 0, 1);
  let homeR = 1;
  const probing = Boolean((window as unknown as { ochStill?: boolean }).ochStill);
  let cam: Camera = home;
  /** How fast a turning Earth comes to rest once it is let go. */
  const GLIDE = 2.1;
  let velLon = 0;
  let velLat = 0;
  let dragging = false;
  let flying = false;
  let visible = true;
  /** At least half of the first screen is in the window. With only a strip of it left above the
      story the Earth is still in view, and still drawn when the visitor turns it, but it does not
      turn by itself: the whole globe would be drawn every frame for an inch of it. */
  let ample = true;
  let touched = false;
  // Set once the place list is in. Until then no frame is asked for.
  let armed = false;
  let hover: Place | undefined;
  /** The city the three lines run to, and one the visitor asked for by name or stepped to with the keys. */
  let tie: Place | undefined;
  let asked: Place | undefined;
  /** Where the pointer lay when a city was asked for. Until it moves from there, the city asked for keeps the lines. */
  let rested: { x: number; y: number } | undefined;
  /** The city the page opens on. */
  let homeCity: Place | undefined;
  /** Where the label stands beside its city: right or left of it, and level with it, below or above. */
  let spot: [number, number] = [1, 0];
  /** The words' boxes, where the lamps are put out (x0, y0, x1, y1 each). */
  let wordBoxes: number[] = [];
  let anchors: { x: number; y: number }[] = [];
  let words = { right: 0, top: 0 };
  let tiesOk = false;
  const pointer = { x: -999, y: -999, in: false };
  const ask = (place: Place | undefined): void => {
    asked = place;
    rested = place ? { x: pointer.x, y: pointer.y } : undefined;
  };

  /* ---------- The turn: left alone, the Earth turns slowly by itself ----------
     It turns as the Earth does under a fixed sun: the ground goes from west to east, so the view
     moves west. It gives way at once to a press, a tap, a key, a typed letter or focus on the
     globe, and starts again, gently, about six seconds after the last of them. A mouse moved
     across the first screen with no button down stops it only while it moves: the turn comes
     back two seconds after the mouse comes to rest. A pointer lying still holds it in one case
     only, where a click right now would open a city: on a ringed light's own target, on the
     city's label or on the nearest-city button. Anywhere else, the open Earth or beside a light
     with no page, it holds nothing (Cayden, 15 December 2026: a mouse usually comes to rest on
     the globe, and any light within reach of the drop used to hold the turn for good). And it
     holds only where the pointer itself came to lie: what the turn has carried under a mouse
     lying still holds nothing, while the Earth turns or once something else has stopped it. It never
     runs with reduced motion, without WebGL, for the still picture's own screenshot, in print,
     in a hidden tab or with the globe scrolled out of view, and the visitor can stop it for the
     rest of the visit (the button that ends the instruction). */
  /** Degrees of longitude a second at full speed: one turn of the Earth in five minutes. Cayden
      asked for about four to start from; at four the city the page opens on had left the picture
      twelve seconds after the lights came on (the sphere is larger than the window, so a degree is
      many pixels), and five gives it and each city after it a quarter longer under its label. A
      test can set its own (window.ochTurn, before the page loads; 0 holds the Earth still). */
  const rate = (window as unknown as { ochTurn?: unknown }).ochTurn;
  const TURN = typeof rate === 'number' && rate >= 0 && rate <= 90 ? rate : 360 / 300;
  /* ---------- The dial: Still, Slow, Fast ----------
     Slow is the turn above. Fast is the visitor's own choice and never the page's: one turn in
     forty-five seconds, and with it the long exposure. Still stops the Earth for the rest of the
     visit (this is the stop that motion starting by itself must have, WCAG 2.2.2; it was a
     switch, "Hold it still", before the dial). The choice lasts for the visit and is stored
     nowhere. Going from one step to another the Earth takes about a second to change its speed.
     The dial is the turn's own control, so a press, a tap or a key on it does not stop the Earth
     as one anywhere else does: only then can the speed ease from one step to the next. */
  /** Degrees a second at Fast: one turn in forty-five seconds. Cayden's starting point, kept after
      looking at stills of 30, 45 and 60 seconds at a desktop's and a phone's size: at 30 a city
      crosses a desktop window in under six seconds, too quick to rest the eye on or to press a
      ringed light, and at 60 the lines are stubs (some 45 px on a desktop, 20 on a phone) that
      read as a smear, not as a long exposure. Never slower than Slow, whatever a test sets Slow to. */
  const FAST = Math.max(360 / 45, TURN);
  /** The three steps' speeds, and the step chosen. */
  const RATES = [0, TURN, FAST];
  let gear = 1;
  /** How long the Earth takes to go from one step's speed to another's. */
  const DIAL_EASE = 1000;
  /** The speed it is leaving, and when it began to (0 once it has arrived). */
  let paceFrom = TURN;
  let paceAt = 0;
  /** Degrees a second the Earth is set to turn at just now: a step's own speed, or on its way from one to another. */
  const pace = (): number => {
    if (!paceAt) return RATES[gear];
    const t = (performance.now() - paceAt) / DIAL_EASE;
    if (t >= 1) {
      paceAt = 0;
      return RATES[gear];
    }
    return lerp(paceFrom, RATES[gear], t * t * (3 - 2 * t));
  };
  /** Degrees a second the turn moved the Earth in this frame: 0 whenever anything holds it. */
  let speed = 0;
  /** The long exposure: seconds the shutter is held open. A light is drawn out as far as the
      Earth turns in that time, less what it turns at Slow, so the line grows from nothing as the
      Earth speeds up from Slow and there is none at Slow or at rest. At Fast that is about three
      degrees of the Earth: about 65 px in the middle of a desktop's picture, 30 on a phone. */
  const EXPOSURE = 0.45;
  /** What the open shutter holds: for each frame of the last EXPOSURE seconds in which the turn
      carried the ground faster than Slow, when the frame ended (the loop's clock, ms), how long it
      was (s) and the speed past Slow (degrees a second). The line is their sum, so it is as long
      as the speed of the moment makes it only while that speed lasts: when anything stops the
      Earth the line is not cut off between one frame and the next, it draws back into its light
      over the shutter's time, at the speed the light had (design review, 15 December 2026: a
      moved mouse at Fast took sixty-five pixels of every light away at a cut). A frame at Slow or
      slower puts nothing in, so at Slow and at rest the sum is nothing at all, not nearly nothing. */
  const shutter: { at: number; step: number; over: number }[] = [];
  const exposed = (at: number): number => {
    const open = at - EXPOSURE * 1000;
    while (shutter.length && shutter[0].at <= open) shutter.shift();
    let sum = 0;
    // The oldest frame counts for the part of it the shutter was open for.
    for (const f of shutter) sum += f.over * Math.min(f.step, (f.at - open) / 1000);
    return sum;
  };
  /** How far the stars drift, as a share of how far the ground under the camera moves. */
  const DRIFT = 0.04;
  /** How far the stars have drifted, in squares of sky (their pattern comes round every 64), and
      the view the drift was last counted from. Each frame carries them on from where they are, by
      what the Earth has turned since the frame before. They used to be placed afresh in every frame
      at the whole turn so far times the drift for one degree, which goes by the picture's size: a
      change of window then moved them by the whole turn so far times the change, more the longer
      the Earth had turned (21 px after twenty seconds at Fast for a window made a tenth narrower). */
  let skyAt = 0;
  let skyFrom: number | undefined;
  /** How long it waits after the visitor's last act (a press, a drag, a key, focus) and after a
      mouse that was only moved comes to rest, how long it takes to come up to speed, and how long
      the opening view is held once the lights are on. */
  const TURN_WAIT = 6000;
  const TURN_MOVE = 2000;
  const TURN_EASE = 3;
  const TURN_OPEN = 1200;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const paper = matchMedia('print');
  /** The lights are on. Before that the Earth keeps the view it opened on. */
  let lit = false;
  let printing = false;
  /** Seconds the turn has run since it last set off, and the moment before which it may not. */
  let spinT = 0;
  let heldUntil = 0;
  let turnTimer = 0;
  /** The pointer has moved since the last frame, and whether it lies on the "nearest city" button. */
  let stirred = false;
  let onWay = false;
  /** The pointer's place is its own: it moved there, or the page found it lying there, and the
      Earth has not turned by itself since. The turn brings nothing to a pointer lying still, and
      what it has carried under one is no more its choice once the Earth has stopped for another
      reason (a key, a tab that comes back): looked at then, a ringed light the turn had brought
      under a parked mouse held the Earth for good after five of sixteen such pauses. */
  let chose = false;
  /** What the browser last said lies under the pointer: the city's label, the nearest-city button.
      "On" them (onTag, onWay) is this and the pointer's own choice together, worked out each frame. */
  let tagUnder = false;
  let wayUnder = false;
  /** Where the pointer lies in the window, as the browser last said. */
  const seen = { x: -999, y: -999 };
  /** Where the pointer was when it last counted as moved (window coordinates). A mouse on a desk
      trembles, and some trackpads send moves that go nowhere: a move counts once the pointer is
      more than three pixels from here. */
  let stirAt = { x: -999, y: -999 };
  const STIR = 3;
  /** A ringed light's own target: a press with a mouse within this many pixels of it opens its
      city, and a pointer lying there holds the turn. The ring itself is 10 to 28 pixels across. */
  const TARGET = 26;
  /** The ringed light the resting pointer lies on, if any. */
  let aimed: Place | undefined;
  /** What held the turn in the last frame: something the visitor did (a drag, a glide, a city
      asked for), or only where the pointer lay. The wait runs from when the hold ends, six
      seconds after the first kind and two after the second. */
  let wasHeld = false;
  let wasOver = false;
  /** The frame's own time when the turn last moved the Earth, or 0 while it is not turning. */
  let turnAt = 0;
  const holdTurn = (wait = TURN_WAIT): void => {
    spinT = 0;
    // A move in the six seconds after a press does not cut them short.
    heldUntil = Math.max(heldUntil, performance.now() + wait);
  };
  /** The capture listeners below hand holdTurn their event; this takes the six seconds. What is
      done on the dial is not the visitor taking the Earth in hand: it holds nothing. */
  const holdFor = (e: Event): void => {
    if (e.target instanceof Node && dial.contains(e.target)) return;
    holdTurn();
  };
  // It also waits while the browser has taken the picture's memory away (a turn would carry the
  // lines and the label across a window with no Earth in it, sixty frames a second, for as long
  // as the memory stayed away) and while less than half of the first screen is in the window.
  const turnAble = (): boolean =>
    pace() > 0 && globe.ok && !globe.away && lit && !probing && !printing && !calm.matches && !paper.matches && ample && document.visibilityState === 'visible';
  /** A choice made with the keyboard or by name is in hand: a name in the search field, or the
      keyboard's focus on the globe, on the city's label or on the nearest-city button. A press
      with a mouse or a finger also leaves focus on the globe, and that is no such choice: it
      holds the turn for its six seconds and no longer. */
  const kept = (): boolean => {
    if (host.classList.contains('is-finding')) return true;
    const at = document.activeElement;
    if (at !== globeEl && at !== tag && at !== nearest) return false;
    return Boolean(asked) || (at as HTMLElement).matches(':focus-visible');
  };
  // The drop: four bodies on a chain. The first keeps to the pointer; each of the others
  // follows the one before it a little late, so the drop draws out behind a fast pointer and
  // closes up into a round when the pointer rests. Their squares sum to one.
  const SHARE = [0.72, 0.5, 0.38, 0.3];
  const chain = [
    { x: new Spring(0, 0, 900, 52), y: new Spring(0, 0, 900, 52) },
    { x: new Spring(0, 0, 120, 12), y: new Spring(0, 0, 120, 12) },
    { x: new Spring(0, 0, 90, 10.5), y: new Spring(0, 0, 90, 10.5) },
    { x: new Spring(0, 0, 64, 9), y: new Spring(0, 0, 64, 9) },
  ];
  const lr = new Spring(0, 0, 150, 19);
  const ex = new Spring(0, 0, 60, 13);
  const ey = new Spring(0, 0, 60, 13);

  // A machine that cannot hold the frame rate gets a smaller picture, never a slower one.
  let quality = 1;
  let slow = 0;
  const pixels = (): number => Math.min(devicePixelRatio || 1, w * h > 1.6e6 ? 1.5 : 2) * quality;
  const tall = (): boolean => w < 740 || w < h * 0.8;
  // The long exposure is the dearest thing the globe draws: every lamp's path is read again at
  // several places. Where frames run long while lights are drawn out, the readings go first (to
  // six tenths, twice at most) and the picture's size only after them, because the picture stays
  // smaller for the rest of the visit and the readings are missed only at Fast. A smaller picture
  // has a shorter line in its own pixels and needs fewer readings for the same line: a phone
  // starts from 8, a wide window from 12, and no line has fewer than 4.
  let lean = 1;
  const READS_LEAST = 4;
  const reads = (): number => Math.max(READS_LEAST, Math.round((tall() ? 8 : 12) * quality * lean));
  /** Where the words stand: the ends of the key's three lines, and the words' own box, which says
      where the three lines may run and where the label may stand (`reach`, `fits`). The box is as
      wide as its longest line, and on a window a mouse has, from 848 px wide to about 1,900, that
      line is the instruction. So it is read with the usual instruction up, whichever one is
      showing, and it is not read again because the instruction changed (`shade` is all that
      asks for; a change in the height of the words is read, where the window is watched below).
      It used to be: the sentence for a view with no page is the shorter one, and a
      lone city that stood beside the words, between where the two sentences end, was within the
      lines' reach while the short one was up and outside it while the usual one was. Each frame
      undid the one before: the instruction, the label and the three lines changed places for as
      long as the city stood there, some eight seconds as the turn carried it past and without
      end on an Earth at rest, or under a mouse lying where the city's name came up (found on
      20 December 2026, from a test that failed once on GitHub's machine). */
  const measure = (): void => {
    const none = host.classList.contains('is-empty');
    if (none) host.classList.remove('is-empty');
    const box = host.getBoundingClientRect();
    anchors = swatches.map((s) => {
      const r = s.getBoundingClientRect();
      return { x: r.right - box.left, y: (r.top + r.bottom) / 2 - box.top };
    });
    const f = form.getBoundingClientRect();
    words = { right: f.right - box.left, top: (lineEls[0]?.getBoundingClientRect().top ?? f.top) - box.top };
    if (none) host.classList.add('is-empty');
    // No star shows under the masthead's words: the site's name on the left, its links or its menu on the right.
    globe.veil.fill(0);
    [...document.querySelectorAll<HTMLElement>('.mast__home, .mast__nav, .mast__menu')]
      .filter((el) => el.getClientRects().length > 0)
      .slice(0, 2)
      .forEach((el, i) => {
        const r = el.getBoundingClientRect();
        globe.veil.set([r.left - box.left - 12, r.top - box.top - 12, r.right - box.left + 12, r.bottom - box.top + 10], i * 4);
      });
    shade();
  };
  /** The lamps go out under each line of the words that is showing, from the window's edge to a
      little past its end. Read with the words as they stand, so also each time the instruction
      changes: that changes which lamps are out and nothing else. */
  const shade = (): void => {
    const box = host.getBoundingClientRect();
    wordBoxes = [];
    for (const el of [...lineEls, fieldRow, hint, hits]) {
      if (wordBoxes.length >= 20 || !el || !el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) continue;
      const size = parseFloat(getComputedStyle(el).fontSize);
      wordBoxes.push(-80, r.top - box.top - 6, r.right - box.left + Math.max(14, size * 0.3), el === hint ? h + 80 : r.bottom - box.top + 6);
    }
  };
  // A place the lines may run to: on the near side, clear of the words and the edges.
  // On a wide window it is also to the right of the headline's line ends, so no line doubles back over the words.
  const usable = (p: Seen, slack = 0): boolean =>
    p.front &&
    p.x > (tall() ? w * 0.07 : Math.max(...anchors.map((a) => a.x), w * 0.3) + 24) - slack &&
    p.x < w * (tall() ? 0.72 : 0.86) + slack &&
    p.y > 104 - slack &&
    p.y < (p.x < words.right + 30 ? words.top - 46 : h * 0.8) + slack;
  // After the Earth has been turned the lines may reach further: anywhere in view that is not under the words.
  // A city well clear of the limb is taken before one seen edge on along it (see the choice of city in the frame).
  const inView = (p: Seen, slack = 0): boolean =>
    p.front && p.x > w * 0.06 - slack && p.x < w * 0.94 + slack && p.y > 96 - slack && p.y < (p.x < words.right + 30 ? words.top - 46 : h * 0.86) + slack;
  const reach = (p: Seen, slack = 0): boolean => (touched ? inView(p, slack) : usable(p, slack));
  // A city to the left of the headline's line ends is met from its right, so no line doubles back over the words.
  const fromRight = (x: number): boolean => !tall() && anchors.length > 0 && x < Math.max(...anchors.map((a) => a.x)) + 24;
  // The middle of the lit picture: where the opening region is centred, and where a city asked for is brought.
  const focusY = (): number => h * (tall() ? 0.3 : 0.42);
  const focusX = (): number => w * (tall() ? 0.5 : 0.6);
  const layout = (): void => {
    w = host.clientWidth;
    h = host.clientHeight;
    // The sphere is larger than the window, so its lit side fills it and the limb arcs across the top.
    // A phone is framed by itself: a smaller sphere, seen more nearly face on, so the lights sit above the words.
    const r = tall() ? Math.max(h * 0.62, w * 0.95) : Math.max(w * 0.85, h * 1.25);
    homeR = r;
    home = homeCamera(w / 2, h * 0.07 + r, r);
    if (!flying) cam = home;
    globe.resize(w, h, pixels(), home.f);
    globe.scale = tall() ? 0.8 : 1;
    measure();
    if (!touched) frameOn();
  };
  // The opening view is composed, not found: the opening city takes a seat in the lit part of the
  // picture, and of a few seats the one that leaves the least light under the words and the most
  // in the open is taken. Before the places are in, the visitor's part of the world stands in.
  const frameOn = (): void => {
    const c = homeCity ?? open;
    const T = tall();
    const xs = T ? [0.42, 0.5, 0.58, 0.66] : [0.58, 0.62, 0.66, 0.7, 0.74];
    const ys = T ? [0.2, 0.24, 0.28, 0.32] : [0.26, 0.3, 0.34, 0.38, 0.42];
    let best = Infinity;
    let pick: View | undefined;
    for (const fx of xs) {
      for (const fy of ys) {
        const at = cast(w * fx, h * fy, home);
        if (!at) continue;
        const v = aim(c.lat, c.lon, at);
        v.lat = clamp(v.lat, -80, 52);
        if (anchors.length && !usable(project(c.lat, c.lon, v, home))) continue;
        let under = 0;
        let clear = 0;
        for (const l of lights) {
          const p = project(l.lat, l.lon, v, home);
          if (!p.front || p.x < 0 || p.x > w || p.y < 60 || p.y > h) continue;
          const m = Math.pow(l.size, 1.5);
          if (p.x < words.right + 40 && p.y > words.top - 30) under += m;
          else clear += m;
        }
        // The picture is for looking at: light in the open counts for most, light lost under the words against.
        const score = 0.35 * under - clear;
        if (score < best) {
          best = score;
          pick = v;
        }
      }
    }
    if (!pick) {
      const at = cast(focusX(), focusY(), home);
      if (!at) return;
      pick = aim(c.lat, c.lon, at);
      pick.lat = clamp(pick.lat, -80, 52);
    }
    Object.assign(view, pick);
  };
  globe.focus = geo(open.lat, open.lon);
  // The still is taken with every lamp lit: its words stand elsewhere in another window.
  globe.hushOn = probing ? 0 : 1;
  if (!globe.ok) {
    // No WebGL: the still stays, with its lines and its label (stillOn, below), and the search and
    // the city index open every city.
    host.classList.add('is-still');
    new ResizeObserver(() => stillOn()).observe(host);
  } else {
    layout();
    new ResizeObserver(() => {
      layout();
      wake();
    }).observe(host);
    // The words can move with no change of window. The dial's line is in the page only for a
    // visitor who has not asked for less motion: asked for or taken back while the page is open,
    // it goes or comes. And the instruction for the arrow keys takes a line more than the usual
    // one in a narrow window. The words stand on the bottom of the picture, so either way the key
    // of voices moves by a line, and the three lines went on starting where its samples had been
    // (found by the break pass on the lone city's fix, 20 December 2026). So the words are read
    // again when their box changes height. A change of width alone is not read: that is the
    // instruction changing its wording, which moves nothing the lines start from (`measure`).
    let wordsHigh = form.getBoundingClientRect().height;
    new ResizeObserver(() => {
      const high = form.getBoundingClientRect().height;
      if (high === wordsHigh) return;
      wordsHigh = high;
      measure();
      wake();
    }).observe(form);
    new IntersectionObserver(
      (seen) => {
        // The browser may hand over more than one report at a time: the last is how things stand.
        const e = seen[seen.length - 1];
        const was = ample;
        visible = e.isIntersecting;
        // Half of the first screen, or half of the window where the window is the smaller.
        ample = visible && e.intersectionRect.height >= Math.min(e.boundingClientRect.height, e.rootBounds?.height ?? innerHeight) / 2;
        // Back in view, the turn eases in again from rest.
        if (ample !== was) spinT = 0;
        if (visible) wake();
      },
      { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] },
    ).observe(host);
  }
  void document.fonts.ready.then(() => {
    measure();
    tiesOk = true;
    if (!touched && globe.ok) frameOn();
    if (!globe.ok) stillOn();
    wake();
  });
  // The place list comes first. The search is the way in for anyone who never touches the globe,
  // so it does not wait behind the Earth's picture or behind the first frame, which are the two
  // heavy things here: nothing is drawn, and the picture is not put up, until the list is in
  // (or has failed). The canvas is hidden until the lights come on, so nothing is lost by it.
  const data = loadPlaces()
    .then((f) => {
      pages = f.pages;
      lights = f.places;
      globe.setLights(lights);
      homeCity = pickHome(lights, pages, open);
      // The lights come on outward from the opening city.
      if (homeCity) globe.focus = geo(homeCity.lat, homeCity.lon);
      if (!touched && globe.ok) frameOn();
      if (!globe.ok) stillOn();
    })
    .catch(() => undefined);
  void data.then(() => {
    armed = true;
    // A test can hand the page a view to start from (window.ochView, set before the page loads),
    // as a visitor's turn would leave it, instead of turning the Earth key by key and waiting.
    const given = (window as unknown as { ochView?: { lat: number; lon: number } }).ochView;
    if (given) {
      touched = true;
      view.lat = clamp(given.lat, -80, 52);
      view.lon = given.lon;
    }
    wake();
    // A name typed before the places arrived is looked up now.
    if (lights.length && input.value.trim()) find();
  });
  const picture = async (): Promise<void> => {
    if (!globe.ok) return;
    const big = globe.maxTexture >= 4096 && Math.max(innerWidth, innerHeight) * (devicePixelRatio || 1) > 1100;
    const url = `${base()}globe/night-${big ? 4096 : 2048}.webp`;
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error('no image');
      const bitmap = await createImageBitmap(await res.blob());
      await data;
      globe.setImage(bitmap);
      bitmap.close();
    } catch {
      await new Promise<void>((resolve) => {
        const img = new Image();
        img.decoding = 'async';
        img.onload = () =>
          void data.then(() => {
            globe.setImage(img);
            resolve();
          });
        img.onerror = () => resolve();
        img.src = url;
      });
    }
  };
  const image = picture();
  // The browser can take the Earth's graphics memory away and hand it back empty (a phone does
  // it to a page left in the background). The globe makes its programs again by itself; the
  // lights and the image are put back from here, the image from the browser's cache, and the
  // picture is drawn again although nothing in the view has changed.
  globe.restored = () => {
    globe.setLights(lights);
    drawn = '';
    wake();
    void picture().then(() => {
      drawn = '';
      wake();
    });
  };
  // The one thing that moves by itself: the lights come on, region by region, in a second and a half.
  void Promise.all([image, data]).then(() => {
    if (!globe.ok) return;
    host.classList.add('is-live');
    wake();
    void tween(
      1500,
      (v) => {
        globe.on = v;
        globe.body = clamp(v / 0.3, 0, 1);
        // The three lines and the city's label arrive with the lights, as part of the same moment.
        host.style.setProperty('--lit', clamp((v - 0.35) / 0.65, 0, 1).toFixed(3));
      },
      (t) => t,
    ).done.then(() => {
      // The opening view is held for a moment, then the Earth sets off.
      lit = true;
      heldUntil = Math.max(heldUntil, performance.now() + TURN_OPEN);
      wake();
    });
  });

  /* ---------- The label's place beside its city ---------- */
  /** The nearest city with a page, named in the instruction when none is in view. */
  let way: Place | undefined;
  let wayAge = 0;
  const findWay = (): void => {
    const at = cast(focusX(), focusY(), cam);
    const here = at && unturn(at, view);
    const next = here ? nearestPage({ name: '', lat: here.lat, lon: here.lon, size: 0, page: -1 }, lights) : undefined;
    wayAge = 0;
    if (next === way && nearest.textContent === (way?.name ?? '')) return;
    way = next;
    nearest.textContent = way?.name ?? '';
  };
  // The label's box for a city at (cx, cy): right or left of it, and level with it, below or above.
  const tagAt = (cx: number, cy: number, [sx, sy]: [number, number]): number[] => {
    const tw = tag.offsetWidth;
    const th = tag.offsetHeight;
    // On a narrow window the label may also stand over its city, as near centred on it as the window allows.
    const x = sx === 0 ? clamp(cx - tw / 2, 8, Math.max(8, w - tw - 8)) : sx > 0 ? cx + (sy ? 16 : 26) : cx - (sy ? 16 : 26) - tw;
    const y = sy === 0 ? cy - th * 0.42 : sy > 0 ? cy + 10 : cy - th - (sx === 0 ? 16 : 10);
    return [x, y, x + tw, y + th];
  };
  const fits = (b: number[]): boolean => b[0] >= 8 && b[2] <= w - 8 && b[1] >= 64 && b[3] <= h - 8 && !(b[0] < words.right + 24 && b[3] > words.top - 20);
  // The label stands on the dark side of its city: of the places it could take, the one with the
  // least light under it. The plain place, to the right and level, is taken where it is as dark as any.
  const seatTag = (l: Place): void => {
    const c = project(l.lat, l.lon, view, cam);
    const side = fromRight(c.x);
    const near = lights
      .map((o) => ({ o, p: project(o.lat, o.lon, view, cam) }))
      .filter(({ o, p }) => o !== l && p.front && Math.abs(p.x - c.x) < 420 && Math.abs(p.y - c.y) < 160 && Math.hypot(p.x - c.x, p.y - c.y) > 9);
    let best = Infinity;
    spot = [0, -1];
    for (const at of [
      [1, 0],
      [1, 1],
      [-1, 0],
      [1, -1],
      [-1, -1],
      [-1, 1],
      [0, -1],
    ] as [number, number][]) {
      // Not where the lines come in: from below as a rule, from the right for a city left of the words.
      if (side ? at[0] > 0 && at[1] === 0 : at[0] < 0 && at[1] > 0) continue;
      const b = tagAt(c.x, c.y, at);
      if (!fits(b)) continue;
      let lit = at[0] > 0 && at[1] === 0 ? 0 : at[0] === 0 ? 400 : 40;
      for (const { o, p } of near) {
        const dx = Math.max(b[0] - p.x, 0, p.x - b[2]);
        const dy = Math.max(b[1] - p.y, 0, p.y - b[3]);
        const d = Math.hypot(dx, dy);
        if (d < 30) lit += o.size * o.size * (1 - d / 30);
      }
      if (lit < best) {
        best = lit;
        spot = at;
      }
    }
  };

  /* ---------- The three lines ---------- */
  // From the end of each voice's sample in the key to the city at (ex, ey).
  /** The three lines as drawn: each a curve from (0, 1) by way of (2, 3) and (4, 5) to (6, 7). */
  let curves: number[][] = [];
  const drawTies = (shown: boolean): void => {
    curves = [];
    ties.forEach((path, i) => {
      const a = anchors[i];
      if (!a || !shown) return path.setAttribute('d', '');
      let c: number[];
      if (fromRight(ex.x)) {
        // Round the end of the words and in from the right.
        const tx = ex.x + 13;
        const ty = ey.x;
        const out = clamp(64 + (a.x - tx) * 0.1, 64, 130);
        const back = clamp((a.x + out - tx) * 0.5, 70, 420);
        c = [a.x, a.y, a.x + out, a.y, tx + back, ty, tx, ty];
      } else {
        // On a narrow window the three would run up as one braid, so each keeps its own track into the city.
        const tx = ex.x + (tall() ? (i - 1) * 5 : 0);
        const ty = ey.x + 13;
        const out = Math.max(70, Math.abs(tx - a.x) * 0.5);
        const up = Math.max(46, (a.y - ty) * 0.55);
        c = [a.x, a.y, a.x + out, a.y, tx, ty + up, tx, ty];
      }
      curves.push(c);
      const [x0, y0, ...rest] = c.map((n) => n.toFixed(1));
      path.setAttribute('d', `M${x0} ${y0}C${rest.join(' ')}`);
    });
  };
  const overlap = (a: number[], b: number[]): boolean => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  /** Whether any of the three lines passes through a box (x0, y0, x1, y1). */
  const onTies = (b: number[]): boolean => {
    for (const c of curves) {
      for (let k = 0; k <= 96; k++) {
        const t = k / 96;
        const u = 1 - t;
        const x = u * u * u * c[0] + 3 * u * u * t * c[2] + 3 * u * t * t * c[4] + t * t * t * c[6];
        const y = u * u * u * c[1] + 3 * u * u * t * c[3] + 3 * u * t * t * c[5] + t * t * t * c[7];
        if (x > b[0] && x < b[2] && y > b[1] && y < b[3]) return true;
      }
    }
    return false;
  };
  /** The drop's note: its size as last written, and the side of the drop it stands on. */
  let noteSize = [0, 0];
  let noteSide = 1;

  /* ---------- No WebGL: the still keeps the three lines and the label ---------- */
  // The still is the opening view drawn once, from a known place: tools/still.mjs writes the
  // picture and config/still.json together. Here that view is laid over the picture as the
  // window shows it (cover, held to the top), so the lines and the label land on the city the
  // picture was framed on. Nothing moves and nothing is drawn.
  const stillOn = (): void => {
    w = host.clientWidth;
    h = host.clientHeight;
    // The page's own rule for which of the two pictures is showing.
    const narrow = host.querySelector<HTMLSourceElement>('.earth__still source')?.media ?? '(max-width: 46rem)';
    const ref = matchMedia(narrow).matches ? STILL.tall : STILL.wide;
    const k = Math.max(w / ref.w, h / ref.h);
    home = cam = homeCamera((w - ref.w * k) / 2 + ref.cx * k, ref.cy * k, ref.r * k);
    view.lat = ref.lat;
    view.lon = ref.lon;
    measure();
    const city = lights.find((l) => l.page >= 0 && pages[l.page]?.id === ref.city);
    const page = city && pages[city.page];
    const end = city && project(city.lat, city.lon, view, cam);
    const shown = Boolean(page && end && tiesOk && end.front && end.x > 24 && end.x < w - 24 && end.y > 72 && end.y < words.top - 30);
    tag.hidden = !shown;
    tag.classList.toggle('is-on', shown);
    host.style.setProperty('--lit', shown ? '1' : '0');
    if (!shown || !city || !page || !end) return drawTies(false);
    tie = city;
    tagName.textContent = city.name;
    tagWhere.textContent = page.country ? `${page.country} · ` : '';
    tag.href = pageUrl(`${page.id}/`);
    ex.x = end.x;
    ey.x = end.y;
    seatTag(city);
    drawTies(true);
    const b = tagAt(end.x, end.y, spot);
    tag.style.transform = `translate3d(${clamp(b[0], 8, Math.max(8, w - (b[2] - b[0]) - 8)).toFixed(1)}px,${b[1].toFixed(1)}px,0)`;
  };

  /** The ringed light a pointer at (x, y) lies on: the nearest on this side of the Earth within `reach` pixels. */
  const ringedAt = (x: number, y: number, reach: number): Place | undefined => {
    let pick: Place | undefined;
    let best = reach;
    for (const l of lights) {
      if (l.page < 0) continue;
      const p = project(l.lat, l.lon, view, cam);
      const d = Math.hypot(p.x - x, p.y - y);
      if (p.front && d < best) {
        best = d;
        pick = l;
      }
    }
    return pick;
  };

  /* ---------- The frame ---------- */
  // The loop runs only while something is changing. At rest it stops, and the page asks the
  // browser for nothing until the visitor moves, types, or the window changes.
  let stop: (() => void) | undefined;
  let quiet = 0;
  /** Where the lines' city stood in the last frame. */
  let ends: { x: number; y: number; to: Place } | undefined;
  const sleep = (): void => {
    stop?.();
    stop = undefined;
    // tools/still.mjs asks where the picture it is about to take was drawn from.
    if (probing && homeCity) host.dataset.view = JSON.stringify({ w, h, cx: home.px, cy: home.py, r: homeR, lat: view.lat, lon: view.lon, city: pages[homeCity.page]?.id });
  };
  const wake = (): void => {
    quiet = 0;
    if (armed && !stop && globe.ok) stop = onFrame(frame);
  };
  /** The timer at the end of the six seconds. A later act puts the return off: then it waits
      again, without waking the loop (a key every few seconds cost 0.75 s of empty frames each). */
  const comeBack = (): void => {
    turnTimer = 0;
    if (!visible) return;
    const left = heldUntil - performance.now();
    if (left > 0) turnTimer = window.setTimeout(comeBack, left + 30);
    else wake();
  };
  let drawn = '';
  const frame = (dt: number, at: number): void => {
    if (!globe.ok) return;
    if (!visible) {
      turnAt = 0;
      shutter.length = 0;
      return sleep();
    }
    // The turn. Anything the visitor has in hand holds it; otherwise it waits out its six
    // seconds asleep (a timer wakes the loop) and then comes up to speed.
    let spun = false;
    // Where the pointer lies is looked at only while its place is its own (see `chose`). The turn
    // never brings a light, the label or the button to a pointer lying still: it has chosen
    // nothing, and a hand's tremble on the mouse does not make it a choice.
    if (stirred) chose = true;
    aimed = pointer.in && !dragging && !flying && chose ? ringedAt(pointer.x, pointer.y, TARGET) : undefined;
    onTag = tagUnder && chose;
    onWay = wayUnder && chose;
    const held = Boolean(dragging || flying || turning || velLon || velLat || kept());
    const over = Boolean(aimed || onTag || onWay);
    if (held || wasHeld) holdTurn();
    else if (over || wasOver) holdTurn(TURN_MOVE);
    wasHeld = held;
    wasOver = over;
    if (held || over) {
      window.clearTimeout(turnTimer);
      turnTimer = 0;
    } else if (!turnAble()) spinT = 0;
    else if (performance.now() < heldUntil) {
      if (!turnTimer) turnTimer = window.setTimeout(comeBack, heldUntil - performance.now() + 30);
    } else {
      // A city asked for by name or with the keys is no longer in hand: the lines keep it only until it turns out of reach.
      if (!spinT && asked) ask(undefined);
      // The turn keeps the clock's time. The loop counts no frame for more than 64 ms, which
      // suits a spring, but by that count a machine drawing six frames a second went round at
      // four tenths of the speed. Half a second at most, so a stall is not a jump.
      const step = turnAt ? clamp((at - turnAt) / 1000, 0, 0.5) : dt;
      turnAt = at;
      spinT += step;
      const s = clamp(spinT / TURN_EASE, 0, 1);
      // Never more than the step's own speed, not by a rounding either: at Slow the lights' line is
      // the speed past Slow, and it must be nothing at all.
      const set = pace();
      speed = Math.min(set, set * s * s * (3 - 2 * s));
      if (speed > TURN) shutter.push({ at, step, over: speed - TURN });
      view.lon -= speed * step;
      if (view.lon < -180) view.lon += 360;
      // The view is no longer the one composed for the opening: a change of window keeps it, and
      // the lines may run to any city in view, as after a visitor's own turn.
      touched = true;
      spun = true;
      // The ground has moved under the pointer: where it lies now is the turn's doing.
      chose = false;
    }
    if (!spun) turnAt = speed = 0;
    // The long exposure is what the turn has carried the ground past Slow with the shutter open
    // (`shutter`): at a steady speed, the shutter's time at the speed past Slow; the faster, the
    // longer the lines; and when anything holds the Earth they draw back into their lights over
    // the shutter's time. Where the picture must be the plain one at once (reduced motion asked
    // for in the middle of a visit, print, the still picture's own screenshot) there are none
    // from that frame on. A phone, a machine that has had to take a smaller picture and one that
    // cannot keep its frames at Fast read each lamp's path fewer times (`reads`).
    if (probing || printing || calm.matches || paper.matches) shutter.length = 0;
    globe.trail = exposed(at);
    globe.taps = reads();
    const trailing = globe.trail > 0;
    if (trailing !== host.classList.contains('is-trailing')) {
      host.classList.toggle('is-trailing', trailing);
      host.classList.add('is-exposed');
    }
    // First light on the limb and the stars belong to an Earth that is set turning: faint at
    // Slow, stronger at Fast, and gone at Still. They follow the step chosen and not the moment's
    // speed, so a hand on the Earth does not make them blink. Where the Earth never turns by
    // itself (reduced motion, the still picture's own screenshot) the picture is the plain one.
    const set = TURN > 0 && !probing && !calm.matches ? pace() : 0;
    globe.dawn = set <= TURN || FAST <= TURN ? (TURN > 0 ? (0.5 * set) / TURN : 0) : lerp(0.5, 1, (set - TURN) / (FAST - TURN));
    globe.stars = TURN > 0 ? clamp(set / TURN, 0, 1) : 0;
    // The stars drift a little with the turn, the same way as the ground and far more slowly.
    const perDeg = (DRIFT * (home.f / (DIST - 1)) * Math.PI) / 180 / Globe.SKY;
    const turned = skyFrom === undefined ? 0 : ((((view.lon - skyFrom) % 360) + 540) % 360) - 180;
    skyFrom = view.lon;
    skyAt = (((skyAt + turned * perDeg) % 64) + 64) % 64;
    globe.sky = [skyAt, view.lat * perDeg];
    if (!dragging && !flying && (velLon || velLat)) {
      view.lon += velLon * dt;
      view.lat = clamp(view.lat + velLat * dt, -80, 52);
      const drag = Math.exp(-GLIDE * dt);
      velLon *= drag;
      velLat *= drag;
      if (Math.abs(velLon) + Math.abs(velLat) < 0.02) velLon = velLat = 0;
    }

    // The drop trails the pointer, on pointer devices only, and never while the Earth is being turned.
    const R = clamp(Math.min(w, h) * 0.125, 72, 122);
    const on = pointer.in && !flying && !dragging && finePointer() && globe.liquid;
    chain.forEach((c, i) => {
      const lead = i ? chain[i - 1] : undefined;
      c.x.target = lead ? lead.x.x : pointer.x;
      c.y.target = lead ? lead.y.x : pointer.y;
      c.x.step(dt);
      c.y.step(dt);
      if (lead) {
        // It stretches, but it does not break.
        const far = Math.hypot(c.x.x - lead.x.x, c.y.x - lead.y.x);
        const most = (SHARE[i - 1] + SHARE[i]) * R * 0.86;
        if (far > most) {
          c.x.x = lead.x.x + ((c.x.x - lead.x.x) * most) / far;
          c.y.x = lead.y.x + ((c.y.x - lead.y.x) * most) / far;
        }
      }
    });
    lr.target = on ? 1 : 0;
    lr.step(dt);
    const grown = clamp(lr.x, 0, 1.15);
    const hx = chain[0].x.x;
    const hy = chain[0].y.x;
    globe.lift = clamp(grown, 0, 1);
    globe.drops = chain.map((c, i) => ({ x: c.x.x, y: c.y.x, r: SHARE[i] * R * grown }));
    // Over the city's label the choice holds, so the label can be reached and pressed.
    hover = onTag ? tie : undefined;
    // The turn alone never brings a light to the pointer: a pointer lying still while the Earth
    // turns under it has chosen nothing, and takes a light only once it moves.
    if (on && !onTag && chose) {
      let best = R * 0.62;
      for (const l of lights) {
        const p = project(l.lat, l.lon, view, cam);
        if (!p.front) continue;
        const d = Math.hypot(p.x - hx, p.y - hy) - (l.page >= 0 ? 16 : 0);
        if (d < best) {
          best = d;
          hover = l;
        }
      }
    }
    // Which city the three lines run to: the one under the drop, the one asked for by name or
    // stepped to with the keys, the city the page opened on, or else the lit page nearest the
    // middle of the picture. Whichever it is, it is kept until it turns out of reach.
    let next = tie;
    const under = hover && hover.page >= 0 ? hover : undefined;
    if (!flying) {
      // A pointer left lying on the Earth is not a choice: a city asked for with the keys or by
      // name keeps the lines until the pointer next moves.
      const pick = (rested ? (asked ?? under) : (under ?? asked)) ?? (tie || touched ? undefined : homeCity);
      const held = next && project(next.lat, next.lon, view, cam);
      if (pick && reach(project(pick.lat, pick.lon, view, cam), 40)) next = pick;
      else if (!held || !reach(held, 24) || !held.clear) {
        next = undefined;
        let best = Infinity;
        // While the Earth turns by itself the next city is taken upstream, on the side the turn
        // brings cities in from, so the lines stay with it for longer before they move on. On a
        // wide window that is still to the right of the headline's line ends, where the lines
        // keep one shape all the way across.
        const fx = !spun ? focusX() : tall() ? w * 0.3 : Math.max(focusX() - w * 0.24, Math.max(...anchors.map((a) => a.x), 0) + 80);
        for (const l of lights) {
          if (l.page < 0) continue;
          const p = project(l.lat, l.lon, view, cam);
          if (!reach(p)) continue;
          // A page with more voices is worth a longer reach. A city seen edge on along the limb is taken only when no other is in view.
          const d = Math.hypot(p.x - fx, (p.y - focusY()) * 1.4) - ((pages[l.page]?.voices ?? 1) - 1) * 90 + (p.clear ? 0 : 4000) + (spun && fromRight(p.x) ? 4000 : 0);
          if (d < best) {
            best = d;
            next = l;
          }
        }
      }
    }
    const first = !tie;
    if (next !== tie) {
      tie = next;
      const page = tie && pages[tie.page];
      tag.hidden = !page;
      if (tie && page) {
        tagName.textContent = tie.name;
        tagWhere.textContent = page.country ? `${page.country} · ` : '';
        tag.href = pageUrl(`${page.id}/`);
        seatTag(tie);
        // The turn passing from one city to the next makes no sound: only the visitor's own choice does.
        if (!first && (!spun || tie === under)) sound.ui('take');
      }
    }
    // No city with a page in view once the Earth has come to rest: the instruction says so and names the nearest.
    // The last degree of a glide takes seconds to run out, and the instruction does not wait for it.
    const gliding = Math.abs(velLon) + Math.abs(velLat) > 1.5;
    // Nor while the lights are drawn out: the lines and the label have stepped aside, and the instruction keeps its words.
    const empty = !tie && touched && !dragging && !flying && !gliding && !turning && !trailing && lights.length > 0;
    // The instruction's change puts other lamps out under it (`shade`). It does not change where the
    // lines may run: that is read from the words with the usual instruction up (`measure`).
    if (empty !== host.classList.contains('is-empty')) {
      if (empty) findWay();
      host.classList.toggle('is-empty', empty && Boolean(way));
      shade();
    } else if (empty && spun && (wayAge += dt) > 0.4) {
      // While the Earth turns by itself over a view with no page, the city named stays the nearest one.
      const was = way;
      findWay();
      if (way !== was) {
        host.classList.toggle('is-empty', Boolean(way));
        shade();
      }
    }
    const end = tie && !flying ? project(tie.lat, tie.lon, view, cam) : undefined;
    if (end) {
      // Carried by the turn, the lines keep to their city exactly: the springs are moved along
      // with it, so they neither trail behind it nor lose a swing that is under way.
      if (spun && ends && ends.to === tie) {
        ex.x += end.x - ends.x;
        ey.x += end.y - ends.y;
      }
      ex.target = end.x;
      ey.target = end.y;
      // The first city is simply there. After that the lines swing from one city to the next.
      if (first || dragging || velLon || velLat) {
        ex.x = end.x;
        ey.x = end.y;
        ex.v = ey.v = 0;
      }
      ex.step(dt);
      ey.step(dt);
    }
    ends = end && tie ? { x: end.x, y: end.y, to: tie } : undefined;
    stirred = false;
    const shown = Boolean(end && tiesOk);
    drawTies(shown);
    let named = shown;
    let tagBox: number[] = [0, 0, 0, 0];
    let label: number[] | undefined;
    if (end && tie) {
      // The label keeps the place it took beside its city, unless that would take it out of the window or onto the lines.
      // And it keeps it while a mouse lies on it by its own move and nothing is moving the view:
      // the label is wider with a mouse on it (its mark lengthens, `.go` in global.css), so one
      // with less room than that left no longer fitted, took another place and left the mouse on
      // the Earth with nothing under it to press. The mouse holds the turn while it is there, and
      // below the label moves over just as far as keeps it whole in the window.
      const lain = onTag && !dragging && !flying && !turning && !velLon && !velLat;
      if (!lain && (!fits(tagAt(ex.x, ey.x, spot)) || (spot[0] > 0 && spot[1] === 0 && fromRight(ex.x)))) seatTag(tie);
      const b = tagAt(ex.x, ey.x, spot);
      const x = clamp(b[0], 8, Math.max(8, w - (b[2] - b[0]) - 8));
      tag.style.transform = `translate3d(${x.toFixed(1)}px,${b[1].toFixed(1)}px,0)`;
      // With no clear place beside its city the label has the one above it, wherever that falls. For a
      // city in the top corner of a phone's window that is the masthead, across the site's name: a
      // visitor's drag could leave it there, and the Earth's own turn brings every city through that
      // corner. There the label is left out, as the drop's note is where it has no room: the lines
      // still run to the city, and its name comes back as the Earth turns on.
      // And while the lights are drawn out into lines the label steps aside with the three lines
      // (they fade, in front.css): the picture is the long exposure and nothing is laid over it.
      // They come back to a city as soon as the Earth is no faster than Slow.
      named = shown && !trailing && b[1] >= 64;
      if (named) label = [x, b[1], x + (b[2] - b[0]), b[3]];
      if (named && !host.classList.contains('is-finding')) tagBox = [x + 3, b[1] + 3, x + (b[2] - b[0]) - 3, b[3] - 3];
    }
    tag.classList.toggle('is-on', named);
    // A light with no page says so in a note beside the drop: to its right, or to its left where
    // the right would put the note across the three lines, the label or the words. Where neither
    // side is clear the note is left out, and comes back as the drop moves on.
    const bare = hover && hover.page < 0 ? hover : undefined;
    let noteX: number | undefined;
    if (bare) {
      if (note.dataset.for !== bare.name) {
        note.dataset.for = bare.name;
        note.textContent = `${bare.name}. No page yet`;
        noteSize = [note.offsetWidth, note.offsetHeight];
      }
      const y = hy - 9;
      const clear = (side: number): number | undefined => {
        const x = side > 0 ? hx + R + 18 : hx - R - 18 - noteSize[0];
        // The note's dark ground reaches a little past its words.
        const b = [x - 18, y - 14, x + noteSize[0] + 18, y + noteSize[1] + 14];
        if (x < 8 || x + noteSize[0] > w - 8 || onTies(b) || (label && overlap(b, label))) return undefined;
        for (let k = 0; k + 3 < wordBoxes.length; k += 4) if (overlap(b, wordBoxes.slice(k, k + 4))) return undefined;
        return x;
      };
      noteX = clear(noteSide);
      if (noteX === undefined) {
        noteX = clear(-noteSide);
        if (noteX !== undefined) noteSide = -noteSide;
      }
      if (noteX !== undefined) note.style.transform = `translate3d(${noteX.toFixed(1)}px,${y.toFixed(1)}px,0)`;
    } else noteSide = 1;
    note.classList.toggle('is-on', noteX !== undefined);
    // Under the words and the label the lamps are out. The fall brings them back as the words leave.
    globe.hush.fill(0);
    globe.hush.set(wordBoxes.slice(0, 20));
    globe.hush.set(tagBox, 20);
    globe.soft.fill(tall() ? 40 : 64);
    globe.soft[5] = 22;

    // Draw only when the picture has changed, so a page at rest costs nothing.
    const now =
      [view.lat, view.lon, cam.f, cam.px, cam.py, cam.eye[0], cam.eye[1], cam.eye[2], globe.on, globe.fall, globe.bloom.v, globe.lift, globe.out, hx, hy, chain[3].x.x, chain[3].y.x, w, h, quality, globe.hushOn]
        .map((n) => n.toFixed(3))
        .join() +
      Array.from(globe.hush, (n) => n.toFixed(0)).join() +
      [globe.trail, globe.dawn, globe.stars, globe.sky[0], globe.sky[1], globe.taps].map((n) => n.toFixed(4)).join() +
      Array.from(globe.veil, (n) => n.toFixed(0)).join();
    if (now === drawn) {
      // The picture has held still for most of a second and nothing is in hand. Counted in
      // time, not frames, so a slow machine goes to rest as soon as a fast one.
      quiet += dt;
      if (quiet > 0.75 && !dragging && !flying && (!end || (ex.resting && ey.resting))) sleep();
      return;
    }
    quiet = 0;
    drawn = now;
    slow = dt > 0.034 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow > 20 && globe.trail > 0 && reads() > READS_LEAST) {
      lean *= 0.6;
      slow = 0;
    } else if (slow > 20 && quality > 0.45) {
      quality = Math.max(0.45, quality * 0.78);
      slow = 0;
      globe.resize(w, h, pixels(), home.f);
    }
    globe.draw(view, cam);
  };

  /* ---------- Turning it: the Earth follows the hand, and keeps turning a little when let go ---------- */
  let last = { x: 0, y: 0, t: 0 };
  let moved = 0;
  const used = (): void => {
    touched = true;
    host.classList.add('is-used');
  };
  // How far the ground under the hand moves for one pixel, near the middle of the picture.
  const degPerPx = (): number => 130 / home.f;
  // A finger's press is not yet the Earth's: it may be the start of a scroll of the page, which the
  // browser takes when the finger sets off up or down (touch-action in front.css). Until the finger
  // has gone eight pixels the press changes nothing, so a scroll leaves the Earth, its lines and its
  // label exactly as they were.
  let waiting = false;
  const take = (): void => {
    waiting = false;
    // A hand on the Earth takes over from a city stepped to with the keys.
    if (!host.classList.contains('is-finding')) ask(undefined);
    turning?.stop();
  };
  // The press ends with nothing chosen and nothing set gliding.
  const drop = (e: PointerEvent): void => {
    dragging = waiting = false;
    velLon = velLat = 0;
    host.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
  };
  /** The lights were drawn out into lines when the press now on the Earth landed (see `release`). */
  let unseen = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (flying) return;
    // The Earth is taken in hand with the main button only. A press with another button is the
    // browser's (its menu, its own scroll): it used to open the city under it as well, and on a
    // Mac, where the menu opens on the press and the release never reaches the page, it left the
    // Earth following the pointer with no button down.
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    dragging = true;
    moved = 0;
    unseen = globe.trail > 0;
    velLon = velLat = 0;
    waiting = e.pointerType === 'touch';
    if (!waiting) take();
    last = { x: e.clientX, y: e.clientY, t: performance.now() };
    canvas.setPointerCapture(e.pointerId);
    host.classList.add('is-dragging');
  });
  let onTag = false;
  /** The page has heard where the mouse is. */
  let met = false;
  /** What the drop closes over: the search field and its matches, where the visitor is typing,
      and the dial, where the visitor is setting the turn. A mouse rests on the dial for as long
      as the lights are lines, and the drop stayed open under it, a lit round behind the three
      words and across the headline (design review, 15 December 2026). */
  const OFF_PICTURE = '.earth__in, .earth__hits, .earth__dial';
  const come = (inside: boolean): void => {
    if (inside && !pointer.in) {
      // The drop opens where the pointer comes in, all of it in one place.
      chain.forEach((c) => {
        c.x.x = pointer.x;
        c.y.x = pointer.y;
        c.x.v = c.y.v = 0;
      });
    }
    pointer.in = inside;
  };
  /** Works out the pointer's place on the first screen from where it lies in the window. */
  const locate = (e?: PointerEvent): void => {
    if (e) {
      seen.x = e.clientX;
      seen.y = e.clientY;
    }
    const r = host.getBoundingClientRect();
    pointer.x = seen.x - r.left;
    pointer.y = seen.y - r.top;
  };
  // The page scrolled under a mouse that did not move: the mouse lies somewhere else on the Earth
  // now, and no move says so. Its place was kept from its last move, so a mouse parked on a ringed
  // light went on holding the Earth after a notch of the wheel had taken the light from under it.
  addEventListener(
    'scroll',
    () => {
      if (!met) return;
      locate();
      if (visible && pointer.in) wake();
    },
    { passive: true },
  );
  // The browser also says when something has come under a mouse that did not move, or gone from
  // under it: the page arriving under a mouse left lying there, the label carried to the pointer
  // or away from it. None of that is a move. It tells the page where a mouse it has not heard
  // from lies, so a mouse parked on a ringed light before the page opened holds the Earth there
  // and one parked anywhere else gets its drop; and it keeps "on the label" and "on the button"
  // true to what is under the pointer now. What is under the pointer is always believed; it
  // holds the turn only while the pointer's place is its own (`chose`, in the frame): a mouse
  // first heard of while the Earth is turning by itself has chosen nothing yet.
  host.addEventListener('pointerover', (e) => {
    if (e.pointerType !== 'mouse') return;
    const over = e.target as Element;
    locate(e);
    // Only a mouse the page has not heard from gets its drop this way: a drop closed for the
    // search field stays closed while the Earth turns to the names typed.
    if (!met) {
      met = true;
      stirAt = { x: e.clientX, y: e.clientY };
      chose = !turnAt;
      come(!over.closest?.(OFF_PICTURE));
    }
    tagUnder = Boolean(over.closest?.('[data-earth-tag]'));
    wayUnder = Boolean(over.closest?.('[data-earth-nearest]'));
    wake();
  });
  host.addEventListener('pointermove', (e) => {
    locate(e);
    // The pointer is in use again once it has really moved, not when the picture moved under it.
    if (rested && Math.hypot(pointer.x - rested.x, pointer.y - rested.y) > 3) rested = undefined;
    const over = e.target as Element;
    // The drop keeps to the picture: it closes over the search field, its matches and the dial.
    const inside = e.pointerType === 'mouse' && !over.closest?.(OFF_PICTURE);
    tagUnder = Boolean(over.closest?.('[data-earth-tag]'));
    wayUnder = Boolean(over.closest?.('[data-earth-nearest]'));
    met = true;
    // A pointer that has really moved stops the turn while it moves, and for two seconds after.
    // Only such a move makes the place it comes to its own: a tremble on the label the turn has
    // carried under the mouse used to stop the Earth there for good.
    // A mouse on the dial is on the turn's own control and not on the Earth: its moves hold
    // nothing, as a press and a key there hold nothing (`holdFor`). Otherwise a mouse stops the
    // Earth dead on its way from one step to the next, and only a finger and the keyboard ever
    // see the speed ease from one to the other (design review, 15 December 2026).
    if (Math.hypot(e.clientX - stirAt.x, e.clientY - stirAt.y) > STIR) {
      stirAt = { x: e.clientX, y: e.clientY };
      if (!dial.contains(over)) {
        stirred = true;
        holdTurn(TURN_MOVE);
      }
    }
    come(inside);
    if (!dragging) return;
    // A mouse that moves with its button up has let go, whether or not the page heard the release
    // (the browser's menu on a Control-click, another window taking the mouse). The Earth is put
    // down where it is, with nothing chosen: otherwise it follows the pointer and never turns again.
    if (e.pointerType === 'mouse' && !(e.buttons & 1)) {
      drop(e);
      return;
    }
    const now = performance.now();
    const dx = e.clientX - last.x;
    const dy = e.clientY - last.y;
    if (waiting) {
      // Measured from the press: `last` stays where the finger came down until the choice is made.
      if (Math.abs(dx) + Math.abs(dy) <= 8) return;
      // Up or down is the page's scroll. The Earth lets go; the browser's cancel may follow.
      if (Math.abs(dy) > Math.abs(dx)) {
        drop(e);
        return;
      }
      take();
    }
    const dt = Math.max(8, now - last.t) / 1000;
    moved += Math.abs(dx) + Math.abs(dy);
    if (moved > 8) used();
    const k = degPerPx();
    view.lon -= dx * k;
    view.lat = clamp(view.lat + dy * k, -80, 52);
    velLon = lerp(velLon, (-dx * k) / dt, 0.5);
    velLat = lerp(velLat, (dy * k) / dt, 0.5);
    last = { x: e.clientX, y: e.clientY, t: now };
  });
  const release = (e: PointerEvent): void => {
    if (!dragging) return;
    // The browser took the finger for a scroll of the page.
    if (e.type === 'pointercancel') {
      drop(e);
      return;
    }
    // A finger that came down and went up where it was: a tap, which is the Earth's.
    if (waiting) take();
    dragging = false;
    host.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    if (performance.now() - last.t > 120 || moved <= 8 || still) velLon = velLat = 0;
    if (moved > 8) return;
    // A press that lands while the lights are drawn out stops the Earth and chooses nothing. The
    // rings are faded then and the lines and the label are away, so nothing on the Earth says
    // which light has a page, and the ground goes by at seventy pixels a second on a phone and
    // twice that on a desktop: such a press is a hand stopping the Earth. It used to open
    // whichever city with a page lay within a finger of it as well (break pass, 15 December 2026:
    // seven of ten taps along the latitudes of northern Europe's cities on a phone). The lines draw
    // back in under half a second, the rings and the label come back with them, and the next
    // press chooses as it always did.
    if (unseen) return;
    // A press without a drag chooses: the light under the drop, or the nearest ringed light under a finger.
    const r = host.getBoundingClientRect();
    const px = e.clientX - r.left;
    const py = e.clientY - r.top;
    let pick = hover && hover.page >= 0 ? hover : undefined;
    // A finger has no drop to say which light it is on. The city the three lines run to is the one
    // the label offers to open, so a tap on or beside its ring opens that city, even where a
    // neighbour's light lies a little nearer: on a phone Philadelphia and Boston sit under New
    // York's ring, and a tap where the lines end used to open Philadelphia.
    if (!pick && e.pointerType !== 'mouse' && tie && tie.page >= 0) {
      const p = project(tie.lat, tie.lon, view, cam);
      if (p.front && Math.hypot(p.x - px, p.y - py) < 24) pick = tie;
    }
    pick ??= ringedAt(px, py, e.pointerType === 'mouse' ? TARGET : 44);
    if (pick) dive(pick);
  };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  host.addEventListener('pointerleave', () => {
    pointer.in = onTag = onWay = tagUnder = wayUnder = false;
    // Only moves on the first screen are heard. Wherever the pointer comes back in, it has moved,
    // also to the very place it left (down from the masthead to where it was a moment ago).
    stirAt = { x: -999, y: -999 };
    wake();
  });
  // The arrow keys step from city to city: the nearest city with a page that lies the way the
  // arrow points, so the lines always have a city and Enter always has one to open. With Shift
  // they give the Earth a push instead, and it comes to rest a step further round, as after a drag.
  const stepTo = (dx: number, dy: number): void => {
    const at = cast(focusX(), focusY(), cam);
    const here = asked ?? tie ?? (at ? { ...unturn(at, view) } : undefined);
    if (!here) return;
    const a = geo(here.lat, here.lon);
    const sub = (u: Vec3, v: Vec3): Vec3 => [u[0] - v[0], u[1] - v[1], u[2] - v[2]];
    const north = unit(sub(geo(Math.min(89.5, here.lat + 0.5), here.lon), a));
    const east = unit(sub(geo(here.lat, here.lon + 0.5), a));
    let best = Infinity;
    let pick: Place | undefined;
    for (const l of lights) {
      if (l.page < 0 || l === here) continue;
      const b = geo(l.lat, l.lon);
      const far = Math.acos(clamp(a[0] * b[0] + a[1] * b[1] + a[2] * b[2], -1, 1));
      // Too near to tell apart on the globe.
      if (far < 0.012) continue;
      const e = b[0] * east[0] + b[1] * east[1] + b[2] * east[2];
      const n = b[0] * north[0] + b[1] * north[1] + b[2] * north[2];
      const along = (e * dx + n * dy) / (Math.hypot(e, n) || 1);
      // Within sixty degrees of the way the arrow points, and straight ahead is preferred.
      if (along < 0.5) continue;
      const score = far / (along * along);
      if (score < best) {
        best = score;
        pick = l;
      }
    }
    if (!pick) return;
    ask(pick);
    turnTo(pick);
  };
  globeEl.addEventListener('keydown', (e) => {
    if (e.target !== globeEl || flying) return;
    const push = (lon: number, lat: number): void => {
      if (!e.shiftKey) return stepTo(Math.sign(lon), Math.sign(lat));
      ask(undefined);
      turning?.stop();
      // A free turn takes the view in hand, as a drag does.
      touched = true;
      if (still) {
        view.lon += lon;
        view.lat = clamp(view.lat + lat, -80, 52);
      } else {
        velLon += lon * GLIDE;
        velLat += lat * GLIDE;
      }
    };
    if (e.key === 'ArrowLeft') push(-24, 0);
    else if (e.key === 'ArrowRight') push(24, 0);
    else if (e.key === 'ArrowUp') push(0, 24);
    else if (e.key === 'ArrowDown') push(0, -24);
    else if (e.key === 'Enter' && (tie || way)) {
      e.preventDefault();
      if (tie) return dive(tie);
      // Nothing to open in this view: Enter turns to the nearest city that has a page.
      ask(way);
      if (way) turnTo(way);
      return;
    } else return;
    used();
    e.preventDefault();
  });
  nearest.addEventListener('click', () => {
    if (!way) return;
    ask(way);
    turnTo(way);
  });
  tag.addEventListener('click', (e) => {
    if (!tie || e.metaKey || e.ctrlKey) return;
    e.preventDefault();
    dive(tie);
  });

  /* ---------- The fall. The Earth turns the city to the middle of the picture, then the camera
     leaves its place and flies down to it: the limb climbs out of the window, nearer lights pass
     wider and faster than far ones, and the city's own light opens until it is all there is. ---------- */
  function dive(l: Place): void {
    const page = pages[l.page];
    if (!page || flying) return;
    const href = pageUrl(`${page.id}/`);
    if (still || !globe.ok) {
      location.href = href;
      return;
    }
    flying = true;
    wake();
    ask(undefined);
    tie = l;
    velLon = velLat = 0;
    sound.ui('turn');
    host.classList.add('is-diving');
    // Any key or press during the fall goes straight to the page.
    let gone = false;
    const skip = (): void => {
      if (gone) return;
      gone = true;
      location.href = href;
    };
    window.setTimeout(() => {
      addEventListener('keydown', skip, { once: true });
      addEventListener('pointerdown', skip, { once: true });
    }, 120);
    const link = document.createElement('link');
    link.rel = 'prefetch';
    link.href = href;
    document.head.append(link);
    const fx = w / 2;
    const fy = h * 0.46;
    const from = { lat: view.lat, lon: view.lon };
    const seat = cast(fx, fy, home) ?? ([0, 0, 1] as Vec3);
    const to = aim(l.lat, l.lon, seat);
    to.lat = clamp(to.lat, -85, 85);
    const dLon = ((((to.lon - from.lon) % 360) + 540) % 360) - 180;
    const far = Math.min(1, (Math.abs(dLon) + Math.abs(to.lat - from.lat)) / 90);
    void tween(
      300 + far * 450,
      (v) => {
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, to.lat, v);
        globe.hushOn = 1 - v;
      },
      ease.io,
    )
      .done.then(() => {
        globe.hushOn = 0;
        host.classList.add('is-falling');
        const city = place(l.lat, l.lon, view);
        const start: Vec3 = [0, 0, DIST];
        // It stops just above the ground, over the city.
        const low: Vec3 = [city[0] * 1.012, city[1] * 1.012, city[2] * 1.012];
        const wide = 0.78 * Math.max(w, h);
        // The glow is measured from the city to the window's farthest corner, as the page it lands on measures it.
        const reach = Math.hypot(Math.max(fx, w - fx), Math.max(fy, h - fy));
        const rate = 4.4;
        return tween(
          1300,
          (v) => {
            // The way left to go shrinks by the same share every moment, which is what falling looks like.
            const s = (Math.exp(-rate * Math.pow(v, 1.5)) - Math.exp(-rate)) / (1 - Math.exp(-rate));
            const eye: Vec3 = [low[0] + (start[0] - low[0]) * s, low[1] + (start[1] - low[1]) * s, low[2] + (start[2] - low[2]) * s];
            // The camera comes round to face the city as it nears it, and its view widens.
            const face = clamp(v / 0.55, 0, 1);
            const turn = face * face * (3 - 2 * face);
            const ahead = unit([city[0] - eye[0], city[1] - eye[1], city[2] - eye[2]]);
            const fwd = unit([ahead[0] * turn, ahead[1] * turn, -1 + (ahead[2] + 1) * turn]);
            const right = unit(cross(fwd, [0, 1, 0]));
            const up = cross(right, fwd);
            const height = Math.hypot(eye[0], eye[1], eye[2]);
            const f = Math.max(home.f * Math.pow(Math.sqrt(Math.max(height * height - 1, 1e-5)) / Math.sqrt(DIST * DIST - 1), 0.6), Math.min(wide, home.f));
            // Whatever the camera does, the city keeps its place in the window.
            const at = projectPoint(city, { eye, right, up, fwd, f, px: 0, py: 0 });
            cam = { eye, right, up, fwd, f, px: fx - at.x, py: fy - at.y };
            globe.fall = clamp((v - 0.3) / 0.45, 0, 1);
            globe.gain = 1 + v * 0.9;
            // The last third: the city's light opens, and at the very end it is the whole picture.
            const open = clamp((v - 0.64) / 0.36, 0, 1);
            globe.bloom = { x: fx, y: fy, v: open * open * GLOW.a, r: lerp(40, reach * GLOW.r, open * open) };
            globe.light = reach * LIGHT.r;
            globe.out = clamp((v - 0.86) / 0.14, 0, 1);
          },
          (t) => t,
        ).done;
      })
      .then(() => {
        if (gone) return;
        gone = true;
        try {
          sessionStorage.setItem('och:arrive', 'dive');
          sessionStorage.setItem('och:from', `${(fx / w).toFixed(4)},${(fy / h).toFixed(4)}`);
        } catch {}
        location.href = href;
      });
  }
  // The fall is its own way into the next page, so the shell's page turn stands aside for it.
  addEventListener('pageswap', (e) => {
    if (flying) (e as Event & { viewTransition?: { skipTransition(): void } }).viewTransition?.skipTransition();
  });
  addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    flying = false;
    globe.gain = 1;
    globe.fall = 0;
    globe.bloom.v = 0;
    globe.out = 0;
    globe.hushOn = 1;
    host.classList.remove('is-diving', 'is-falling');
    layout();
    wake();
  });

  /* ---------- "in your city": the last line of the headline is the search ---------- */
  interface Row {
    place: Place;
    /** The page this row opens: the place's own, or the nearest place that has one. */
    open?: Place;
  }
  let found: Row[] = [];
  let sel = 0;
  // Turn the globe to show a place without opening it.
  let turning: { stop(): void } | undefined;
  const turnTo = (l: Place): void => {
    if (flying || !globe.ok) return;
    touched = true;
    wake();
    turning?.stop();
    velLon = velLat = 0;
    const from = { lat: view.lat, lon: view.lon };
    const seat = cast(focusX(), focusY(), home) ?? ([0, 0, 1] as Vec3);
    const to = aim(l.lat, l.lon, seat);
    to.lat = clamp(to.lat, -80, 52);
    const dLon = ((((to.lon - from.lon) % 360) + 540) % 360) - 180;
    const t = tween(
      900,
      (v) => {
        if (flying || dragging) return;
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, to.lat, v);
      },
      ease.io,
    );
    turning = t;
    void t.done.then(() => {
      if (turning === t) turning = undefined;
      wake();
    });
  };
  const choose = (i: number, turn = true): void => {
    sel = i;
    [...hits.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === sel)));
    const row = found[sel];
    input.setAttribute('aria-activedescendant', row ? `earth-hit-${sel}` : '');
    ask(row?.open);
    if (row && turn) turnTo(row.open ?? row.place);
    if (!row) return;
    const page = row.open && pages[row.open.page];
    status.textContent =
      row.open === row.place ? `${row.place.name}, ${page?.country ?? ''}. Enter opens it.` : page ? `${row.place.name} has no page yet. Enter opens the nearest city that has one, ${page.name}.` : `${row.place.name} has no page yet.`;
  };
  const paint = (): void => {
    const text = input.value.trim();
    hits.replaceChildren(
      ...found.map((row, i) => {
        const li = document.createElement('li');
        li.id = `earth-hit-${i}`;
        li.setAttribute('role', 'option');
        const name = document.createElement('b');
        name.textContent = row.place.name;
        const where = document.createElement('span');
        where.className = 'label';
        const page = row.open && pages[row.open.page];
        where.textContent = row.open === row.place ? (page?.country ?? '') : page ? `No page yet. Nearest with one: ${page.name}` : 'No page yet, and none nearby';
        const go = document.createElement('i');
        go.className = 'go';
        li.append(name, where, go);
        li.addEventListener('click', () => row.open && dive(row.open));
        li.addEventListener('pointerenter', (e) => e.pointerType === 'mouse' && i !== sel && choose(i));
        return li;
      }),
    );
    if (text && !found.length) {
      const li = document.createElement('li');
      li.className = 'none label';
      li.textContent = 'No light by that name. Cities, at the top, lists every page.';
      hits.append(li);
      status.textContent = li.textContent;
    }
    if (!text) status.textContent = '';
    input.setAttribute('aria-expanded', String(found.length > 0));
    host.classList.toggle('is-finding', Boolean(text));
    measure();
    choose(0);
  };
  function find(): void {
    used();
    found = match(input.value, lights, tall() ? 3 : 4).map((place) => ({ place, open: place.page >= 0 ? place : nearestPage(place, lights, NEAR) }));
    paint();
  }
  input.addEventListener('input', find);
  input.addEventListener('focus', () => (pointer.in = false));
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!found.length) return;
      e.preventDefault();
      // The list is drawn upwards from the field, so the up arrow moves away from it.
      choose((sel + (e.key === 'ArrowUp' ? 1 : -1) + found.length) % found.length);
    } else if (e.key === 'Escape' && input.value) {
      input.value = '';
      found = [];
      paint();
    }
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const open = found[sel]?.open;
    if (open) dive(open);
  });

  // Anything the visitor does wakes the loop. Every change the frame draws starts from one of these.
  for (const kind of ['pointermove', 'pointerdown', 'pointerup', 'pointercancel', 'keydown', 'keyup', 'wheel', 'touchstart', 'focusin', 'focusout', 'input', 'click'])
    addEventListener(kind, wake, { capture: true, passive: true });
  addEventListener('resize', wake);

  /* ---------- What holds the turn, and what switches it off ---------- */
  // A press, a tap, a key or a typed letter anywhere on the page, and focus coming to the first
  // screen, stop the turn at once. These are heard before the listeners above wake the loop.
  for (const kind of ['pointerdown', 'touchstart', 'keydown', 'input', 'click']) addEventListener(kind, holdFor, { capture: true, passive: true });
  host.addEventListener('focusin', holdFor);
  // The visitor's own dial ends the instruction: Still stops the turn for the rest of the visit,
  // Slow and Fast set it going at their speeds. One of the three is always chosen, and the
  // keyboard's focus stays with the one that is.
  const setGear = (to: number, focus = false): void => {
    const n = clamp(Math.round(to), 0, steps.length - 1);
    if (focus) steps[n]?.focus();
    if (n === gear) return;
    paceFrom = pace();
    paceAt = performance.now();
    gear = n;
    steps.forEach((b, i) => {
      b.setAttribute('aria-checked', String(i === gear));
      b.tabIndex = i === gear ? 0 : -1;
    });
    // Asked to turn, or to turn at another speed, it does so without the wait.
    if (gear) heldUntil = performance.now();
    wake();
  };
  dial.addEventListener('click', (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>('[data-speed]');
    if (b) setGear(steps.indexOf(b));
  });
  // The arrow keys go from step to step and stop at the ends: Fast does not come round to Still.
  dial.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const to = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? gear + 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? gear - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? steps.length - 1 : undefined;
    if (to === undefined) return;
    e.preventDefault();
    setGear(to, true);
  });
  // A tab that comes back, a page that has been printed and a change of the reduced-motion
  // setting all start from rest: the turn eases in again, or stays off.
  const rest = (): void => {
    spinT = 0;
    turnAt = 0;
    wake();
  };
  document.addEventListener('visibilitychange', rest);
  calm.addEventListener('change', rest);
  paper.addEventListener('change', rest);
  addEventListener('beforeprint', () => {
    printing = true;
    rest();
  });
  addEventListener('afterprint', () => {
    printing = false;
    rest();
  });
  wake();
};
void afterPaint().then(begin);
