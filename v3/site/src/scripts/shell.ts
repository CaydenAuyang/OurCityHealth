// The shell's behaviour: when a page begins, fetching ahead, the city index and the
// sound switch. Every page works with this file missing.
import { sound } from './audio';
import { emit } from './core';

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
  document.addEventListener(
    'pointerenter',
    (e) => {
      const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
      if (local(a)) prefetch(a.href);
    },
    true,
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
soundSwitch();
