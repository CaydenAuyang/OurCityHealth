// The shell's behaviour: the loader, the page turn, the city index, the sound
// switch and the pointer. Every page works with this file missing.
import { sound } from './audio';
import { Spring, emit, finePointer, onFrame, reduced, tween, ease } from './core';

const root = document.documentElement;
(window as unknown as { ochUp?: boolean }).ochUp = true;
const still = reduced();

/* ---------- Loader: the staff draws while the years run ---------- */
function runLoader(): void {
  const el = document.querySelector<HTMLElement>('[data-loader]');
  const go = (): void => {
    (window as unknown as { ochReady?: boolean }).ochReady = true;
    emit('och:ready');
  };
  if (!el || !root.classList.contains('is-loading')) {
    go();
    return;
  }
  const years = (el.dataset.years ?? '').split(',').filter(Boolean);
  const out = el.querySelector<HTMLElement>('[data-loader-year]');
  const door = el.dataset.door ?? 'door';
  let ended = false;
  const end = (): void => {
    if (ended) return;
    ended = true;
    run.stop();
    try {
      sessionStorage.setItem(`och:seen:${door}`, '1');
    } catch {}
    el.style.setProperty('--p', '1');
    if (out && years.length) out.textContent = years[years.length - 1];
    el.classList.add('is-out');
    go();
    window.setTimeout(() => {
      root.classList.remove('is-loading');
      el.remove();
    }, 900);
    removeEventListener('keydown', end);
    el.removeEventListener('pointerdown', end);
  };
  // The page's own work (a texture, a data file) can hold the last tenth of the line.
  let held = false;
  window.setTimeout(() => (held = true), 4500);
  const run = tween(
    1900,
    (v) => {
      el.style.setProperty('--p', (v * 0.92).toFixed(4));
      if (out && years.length) out.textContent = years[Math.min(years.length - 1, Math.floor(v * years.length))];
    },
    ease.io,
  );
  run.done.then(() => {
    const hold: Promise<unknown> = (window as unknown as { ochHold?: Promise<unknown> }).ochHold ?? Promise.resolve();
    hold.then(
      () => (held = true),
      () => (held = true),
    );
    const wait = (): void => {
      if (ended) return;
      if (held) end();
      else window.setTimeout(wait, 60);
    };
    wait();
  });
  addEventListener('keydown', end);
  el.addEventListener('pointerdown', end);
}

/* ---------- Page turn: the five staff bands close over the page, and open on the next ---------- */
const CURTAIN_MS = 620 + 4 * 50;
function turnTo(href: string, kind = 'turn'): void {
  try {
    sessionStorage.setItem('och:arrive', kind);
  } catch {}
  sound.ui('turn');
  root.classList.add('is-leaving');
  window.setTimeout(() => {
    location.href = href;
  }, CURTAIN_MS);
}
/** Other scripts (a door's dive) hand the visitor on through this. */
(window as unknown as { ochGo?: (href: string, kind?: string) => void }).ochGo = (href, kind) => {
  if (still) location.href = href;
  else if (kind && kind !== 'turn') {
    try {
      sessionStorage.setItem('och:arrive', kind);
    } catch {}
    location.href = href;
  } else turnTo(href);
};

/**
 * A front door's way into a city: light opens from a point (or from the playhead's line),
 * fills the window, and the city page picks it up (scripts/arrive.ts).
 */
(window as unknown as { ochDive?: (href: string, at?: { x: number; y: number; shape?: 'point' | 'bar' }) => void }).ochDive = (href, at) => {
  if (still) {
    location.href = href;
    return;
  }
  const el = document.querySelector<HTMLElement>('[data-bloom]');
  const x = at ? at.x / innerWidth : 0.5;
  const y = at ? at.y / innerHeight : 0.5;
  if (el) {
    el.dataset.shape = at?.shape ?? 'point';
    el.style.setProperty('--bx', `${(x * 100).toFixed(2)}%`);
    el.style.setProperty('--by', `${(y * 100).toFixed(2)}%`);
  }
  try {
    sessionStorage.setItem('och:arrive', 'dive');
    sessionStorage.setItem('och:from', `${x.toFixed(4)},${y.toFixed(4)}`);
  } catch {}
  sound.ui('turn');
  // One frame so the starting shape is painted before it opens.
  requestAnimationFrame(() => root.classList.add('is-diving'));
  window.setTimeout(() => {
    location.href = href;
  }, 840);
};

/** Fetch a page the visitor is about to open, so the turn lands on a ready page. */
const fetched = new Set<string>();
function prefetch(href: string): void {
  if (fetched.has(href)) return;
  fetched.add(href);
  const link = document.createElement('link');
  link.rel = 'prefetch';
  link.href = href;
  document.head.append(link);
}
(window as unknown as { ochPrefetch?: (href: string) => void }).ochPrefetch = prefetch;

function pageTurns(): void {
  document.addEventListener(
    'pointerenter',
    (e) => {
      const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
      if (a && a.origin === location.origin && a.pathname !== location.pathname && !/\.\w+$/.test(a.pathname)) prefetch(a.href);
    },
    true,
  );
  if (root.dataset.arrive === 'turn') {
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        root.classList.add('is-arrived');
        window.setTimeout(() => {
          delete root.dataset.arrive;
          root.classList.remove('is-arrived');
        }, CURTAIN_MS + 60);
      }),
    );
  }
  // A page restored from the back/forward cache must not come back with its curtain closed.
  addEventListener('pageshow', (e) => {
    if (e.persisted) root.classList.remove('is-leaving', 'is-diving');
  });
  if (still) return;
  document.addEventListener('click', (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
    if (!a || a.target || a.hasAttribute('download') || a.dataset.noTurn !== undefined) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    if (url.pathname === location.pathname && url.search === location.search) return;
    if (/\.(json|csv|pdf|png|jpg|svg|xml|txt)$/i.test(url.pathname)) return;
    e.preventDefault();
    if (a.dataset.dive !== undefined) {
      const r = a.getBoundingClientRect();
      (window as unknown as { ochDive: (href: string, at: { x: number; y: number }) => void }).ochDive(a.href, { x: e.clientX || r.left + r.width / 2, y: e.clientY || r.top + r.height / 2 });
    } else turnTo(a.href);
  });
}

/* ---------- The city index: the footer's list, opened over the page ---------- */
function cityIndex(): void {
  const panel = document.querySelector<HTMLElement>('[data-cities]');
  const openers = [...document.querySelectorAll<HTMLElement>('[data-cities-open]')];
  const close = panel?.querySelector<HTMLElement>('[data-cities-close]');
  if (!panel || !openers.length) return;
  panel.querySelectorAll<HTMLElement>('.cities li').forEach((li, n) => li.style.setProperty('--n', String(Math.min(n, 14))));
  let from: HTMLElement | null = null;
  const set = (open: boolean): void => {
    panel.classList.toggle('is-open', open);
    root.classList.toggle('is-locked', open);
    openers.forEach((o) => o.setAttribute('aria-expanded', String(open)));
    if (close) close.hidden = !open;
    if (open) {
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.scrollTop = 0;
      (close ?? panel.querySelector<HTMLElement>('a'))?.focus({ preventScroll: true });
    } else {
      panel.removeAttribute('role');
      panel.removeAttribute('aria-modal');
      from?.focus({ preventScroll: true });
    }
  };
  openers.forEach((o) =>
    o.addEventListener('click', (e) => {
      e.preventDefault();
      from = o;
      set(!panel.classList.contains('is-open'));
    }),
  );
  close?.addEventListener('click', () => set(false));
  addEventListener('keydown', (e) => {
    if (!panel.classList.contains('is-open')) return;
    if (e.key === 'Escape') set(false);
    if (e.key === 'Tab') {
      // Keep the focus inside the open index.
      const items = [...panel.querySelectorAll<HTMLElement>('a[href], button:not([hidden])')];
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  });
}

/* ---------- Sound switch ---------- */
function soundSwitch(): void {
  const btn = document.querySelector<HTMLButtonElement>('[data-sound]');
  if (!btn) return;
  btn.hidden = false;
  const state = btn.querySelector<HTMLElement>('[data-sound-state]');
  sound.onChange((on) => {
    btn.setAttribute('aria-pressed', String(on));
    if (state) state.textContent = on ? 'on' : 'off';
  });
  btn.addEventListener('click', () => {
    if (sound.on) sound.disable();
    else void sound.enable().then(() => sound.ui('take'));
  });
  // Sound asked for earlier in this visit comes back with the first gesture on the new page.
  if (sound.wanted) {
    const wake = (): void => {
      removeEventListener('pointerdown', wake);
      removeEventListener('keydown', wake);
      if (!sound.on) void sound.enable();
    };
    addEventListener('pointerdown', wake);
    addEventListener('keydown', wake);
  }
}

/* ---------- Pointer: a ring that trails the cursor and closes on things that act ---------- */
function pointer(): void {
  const el = document.querySelector<HTMLElement>('[data-pointer]');
  if (!el || still || !finePointer()) return;
  const x = new Spring(-100, -100, 420, 34);
  const y = new Spring(-100, -100, 420, 34);
  const s = new Spring(0.4, 0.4, 300, 24);
  let seen = false;
  let stop: (() => void) | undefined;
  const loop = (): void => {
    stop ??= onFrame((dt) => {
      el.style.setProperty('--x', `${x.step(dt).toFixed(1)}px`);
      el.style.setProperty('--y', `${y.step(dt).toFixed(1)}px`);
      el.style.setProperty('--s', s.step(dt).toFixed(3));
      if (x.resting && y.resting && s.resting) {
        stop?.();
        stop = undefined;
      }
    });
  };
  addEventListener(
    'pointermove',
    (e) => {
      if (e.pointerType !== 'mouse') return;
      if (!seen) {
        seen = true;
        x.x = e.clientX;
        y.x = e.clientY;
        el.classList.add('is-on');
      }
      x.target = e.clientX;
      y.target = e.clientY;
      const t = e.target as Element;
      // Things that draw their own cursor (a stave's playhead, the globe's lens) take the ring away.
      const own = t.closest?.('[data-own-pointer], .stave__plot');
      const act = !own && t.closest?.('a, button, [role="button"], label, summary');
      el.classList.toggle('is-off', Boolean(own));
      el.classList.toggle('is-link', Boolean(act));
      s.target = act ? 0.32 : 1;
      loop();
    },
    { passive: true },
  );
  document.addEventListener('pointerleave', () => el.classList.remove('is-on'));
  document.addEventListener('pointerenter', () => seen && el.classList.add('is-on'));
  addEventListener('pointerdown', () => {
    s.v -= 3;
    loop();
  });
}

runLoader();
pageTurns();
cityIndex();
soundSwitch();
pointer();
