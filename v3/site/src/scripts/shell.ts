// The shell's behaviour: when a page begins, fetching ahead, the city index and the
// sound switch. Every page works with this file missing.
import { sound } from './audio';
import { emit, reduced } from './core';
import { fold } from '../lib/fold';

const root = document.documentElement;
(window as unknown as { ochUp?: boolean }).ochUp = true;

/* ---------- Ready: a page begins when its type is in, and never waits long for it ---------- */
function begin(): void {
  const go = (): void => {
    if ((window as unknown as { ochReady?: boolean }).ochReady) return;
    (window as unknown as { ochReady?: boolean }).ochReady = true;
    root.classList.add('is-ready');
    emit('och:ready');
  };
  window.setTimeout(go, 700);
  void document.fonts?.ready.then(go, go);
}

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

/* ---------- Page turn: the browser's own, drawn in styles/shell.css. Here: fetch ahead, and the sound ---------- */
function pageTurns(): void {
  const local = (a: HTMLAnchorElement | null): a is HTMLAnchorElement => Boolean(a && a.origin === location.origin && a.pathname !== location.pathname && !/\.\w+$/.test(a.pathname));
  const ahead = (e: Event): void => {
    const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
    if (local(a)) prefetch(a.href);
  };
  // A page is fetched ahead when the pointer comes to its link, not when the link comes to the
  // pointer. The browser reports a link "entered" either way, and on the front door the Earth's
  // own turn carries the city's label under a mouse that is lying still: that fetched one city's
  // page after another with nobody asking. So a mouse fetches ahead when it moves on a link (a
  // link that slides under it sends no move), and a finger or a pen when it comes down on one.
  // A hand resting on a mouse sends moves of a pixel, and some trackpads moves that go nowhere:
  // those are no coming to a link, and the label that slid under such a mouse had its page
  // fetched all the same. A move counts once the mouse is more than three pixels from where it
  // last counted, the front door's own measure of a mouse at rest. The first the page hears of a
  // mouse only says where it lies: a mouse left on a link since before the page opened has not
  // come to it, and its first tremble fetched that link's page.
  let at: { x: number; y: number } | undefined;
  document.addEventListener('pointerenter', (e) => (e as PointerEvent).pointerType !== 'mouse' && ahead(e), true);
  document.addEventListener(
    'pointermove',
    (e) => {
      if (e.pointerType !== 'mouse') return;
      const was = at;
      if (was && Math.hypot(e.clientX - was.x, e.clientY - was.y) <= 3) return;
      at = { x: e.clientX, y: e.clientY };
      if (was) ahead(e);
    },
    { capture: true, passive: true },
  );
  document.addEventListener('focusin', (e) => {
    const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
    if (local(a)) prefetch(a.href);
  });
  document.addEventListener('click', (e) => {
    const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
    if (!e.defaultPrevented && local(a)) sound.ui('turn');
  });
}

/* ---------- The city index: the footer's list, opened over the page ---------- */
function cityIndex(): void {
  const panel = document.querySelector<HTMLElement>('[data-cities]');
  const openers = [...document.querySelectorAll<HTMLElement>('[data-cities-open]')];
  const close = panel?.querySelector<HTMLElement>('[data-cities-close]');
  if (!panel || !openers.length) return;
  // The rows come in from the top, both columns at once: each name waits by its row on the screen,
  // not by its place in the list (the second column's names waited for the whole first column).
  const rows = (): void => {
    const lis = [...panel.querySelectorAll<HTMLElement>('.cities li')].filter((li) => li.getClientRects().length > 0);
    const top = lis[0]?.getBoundingClientRect().top ?? 0;
    const tall = lis[0]?.getBoundingClientRect().height || 1;
    for (const li of lis) li.style.setProperty('--n', String(Math.min(Math.max(Math.round((li.getBoundingClientRect().top - top) / tall), 0), 14)));
  };
  let from: HTMLElement | null = null;
  const set = (open: boolean): void => {
    panel.classList.toggle('is-open', open);
    root.classList.toggle('is-locked', open);
    openers.forEach((o) => o.setAttribute('aria-expanded', String(open)));
    if (close) close.hidden = !open;
    if (open) {
      rows();
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.scrollTop = 0;
      (close ?? panel.querySelector<HTMLElement>('a'))?.focus({ preventScroll: true });
    } else {
      panel.removeAttribute('role');
      panel.removeAttribute('aria-modal');
      // On a phone the link that opened the index is back inside the folded menu: focus goes to the menu.
      const shown = from && from.getClientRects().length > 0 && getComputedStyle(from).visibility !== 'hidden';
      (shown ? from : document.querySelector<HTMLElement>('[data-menu]'))?.focus({ preventScroll: true });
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
      // Keep the focus inside the open index: its links, its buttons and the field, where they are shown.
      const items = [...panel.querySelectorAll<HTMLElement>('a[href], button:not([hidden]), input')].filter((el) => el.getClientRects().length > 0);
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

/* ---------- On a phone: the city list folds under a field that finds a city by name ---------- */
function cityFind(): void {
  const panel = document.querySelector<HTMLElement>('[data-cities]');
  const find = panel?.querySelector<HTMLElement>('[data-cities-find]');
  const q = panel?.querySelector<HTMLInputElement>('[data-cities-q]');
  if (!panel || !find || !q) return;
  find.hidden = false;
  const none = panel.querySelector<HTMLElement>('[data-cities-none]');
  // Each city's key is its name, then its name in its own language and its country, set apart by "|",
  // folded the same way as what is typed (lib/fold.ts). A name in its own language can be two
  // characters (香港), so its words count for the short rule too.
  const items = [...panel.querySelectorAll<HTMLLIElement>('.cities li[data-k]')].map((li) => {
    const k = li.dataset.k ?? '';
    const [name = '', local = '', country = ''] = k.split('|');
    // The country's entries (its name, then the words people type for it) are set apart by ";".
    return { li, k, words: `${name} ${local}`.split(/[\s,.()'’-]+/).filter(Boolean), country: country.split(';') };
  });
  const run = (): void => {
    const t = fold(q.value);
    panel.classList.toggle('is-finding', t !== '');
    let shown = 0;
    for (const it of items) {
      // One or two letters find the names with a word that starts with them, or a country by a short
      // name of its own (UK, US), never a small word inside a longer one ("of" in "united states of
      // america"); more find them anywhere in the name, its local form or its country.
      const hit = !t || (t.length < 3 ? it.words.some((w) => w.startsWith(t)) || it.country.includes(t) : it.k.includes(t));
      it.li.hidden = !hit;
      if (hit) shown += 1;
    }
    if (none) none.hidden = !t || shown > 0;
  };
  q.addEventListener('input', run);
  q.addEventListener('search', run);
  q.addEventListener('keydown', (e) => {
    // Escape empties a field that has words in it, and only then (the index's own handler) closes
    // the index over the page. Left to the browser, Chromium emptied the field without an input
    // event and the list stayed narrowed to what had been typed.
    if (e.key === 'Escape' && q.value) {
      e.preventDefault();
      e.stopPropagation();
      q.value = '';
      run();
      return;
    }
    // Go: the first city found opens. Not the Enter that finishes a word in an input method.
    if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229 || !fold(q.value)) return;
    const first = items.find((it) => !it.li.hidden)?.li.querySelector('a');
    if (!first) return;
    e.preventDefault();
    first.click();
  });
  // The whole list, folded and unfolded in place. Without script the same link opens it by its address.
  const all = panel.querySelector<HTMLAnchorElement>('[data-cities-all]');
  const word = all?.querySelector<HTMLElement>('[data-cities-all-word]');
  if (!all) return;
  const unfold = (open: boolean): void => {
    panel.classList.toggle('is-unfolded', open);
    // Folded by the link, the list stays folded even on a page opened at #cities (styles/shell.css).
    panel.classList.toggle('is-folded', !open);
    all.setAttribute('aria-expanded', String(open));
    if (word) word.textContent = open ? 'Fold the list' : 'Show every city';
  };
  // A page opened at #cities (a shared address, or the link pressed before this script ran) shows
  // the list unfolded: the link says so and folds it.
  // Read from the address: the browser may not have matched :target yet when this runs.
  unfold(location.hash === `#${panel.id}`);
  all.addEventListener('click', (e) => {
    e.preventDefault();
    unfold(!panel.classList.contains('is-unfolded'));
  });
  // On a phone the keyboard covers the lower half of the screen, where the footer's field sits: the
  // field rises to the top of what is left, so the cities found show above the keys.
  const lift = (): void => {
    if (panel.classList.contains('is-open') || !matchMedia('(max-width: 44rem)').matches) return;
    const vv = window.visualViewport;
    const room = vv?.height ?? innerHeight;
    if (q.getBoundingClientRect().top < room * 0.3) return;
    q.scrollIntoView({ block: 'start', behavior: reduced() ? 'auto' : 'smooth' });
  };
  q.addEventListener('focus', () => {
    // The list opens under the field, so there are cities to read and room for the field to rise.
    if (!panel.classList.contains('is-open') && !panel.classList.contains('is-unfolded')) unfold(true);
    const vv = window.visualViewport;
    if (!vv) return lift();
    // Wait for the keyboard: the visible area shrinks when it opens, or not at all on some phones.
    let done = false;
    const once = (): void => {
      if (done) return;
      done = true;
      vv.removeEventListener('resize', once);
      lift();
    };
    vv.addEventListener('resize', once);
    setTimeout(once, 400);
  });
  q.addEventListener('input', lift);
}

/* ---------- A phone's menu: one button that opens the masthead's links ---------- */
function menu(): void {
  const mast = document.querySelector<HTMLElement>('.mast');
  const btn = mast?.querySelector<HTMLButtonElement>('[data-menu]');
  const word = btn?.querySelector<HTMLElement>('[data-menu-word]');
  if (!mast || !btn) return;
  const set = (open: boolean): void => {
    mast.classList.toggle('is-open', open);
    btn.setAttribute('aria-expanded', String(open));
    if (word) word.textContent = open ? 'Close' : 'Menu';
  };
  btn.addEventListener('click', () => set(!mast.classList.contains('is-open')));
  mast.querySelector('nav')?.addEventListener('click', (e) => {
    if ((e.target as Element).closest('a')) set(false);
  });
  addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !mast.classList.contains('is-open')) return;
    set(false);
    btn.focus();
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

begin();
pageTurns();
menu();
cityIndex();
cityFind();
soundSwitch();
