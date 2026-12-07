// Front door B: the findings turn, one at a time. A playhead crosses the lines at
// reading speed and the next finding follows it. The pointer can take the playhead.
// The city's name in the sentence is the search field.
import { sound } from './audio';
import { clamp, monthShort, onFrame, pageUrl, ready, reduced } from './core';
import { loadPlaces, match, nearestPage, type Place, type Places } from './find';

const wrap = document.querySelector<HTMLElement>('[data-finds]');
if (wrap) {
  const root = document.documentElement;
  const finds = [...wrap.querySelectorAll<HTMLElement>('[data-find]')];
  const nav = wrap.querySelector<HTMLElement>('[data-finds-nav]');
  const buttons = [...wrap.querySelectorAll<HTMLButtonElement>('[data-find-go]')];
  const pause = wrap.querySelector<HTMLButtonElement>('[data-finds-pause]');
  const pauseLabel = wrap.querySelector<HTMLElement>('[data-finds-pause-label]');
  const form = wrap.querySelector<HTMLFormElement>('[data-finds-find]');
  const input = form?.querySelector<HTMLInputElement>('input');
  const hits = wrap.querySelector<HTMLElement>('[data-finds-hits]');
  const status = wrap.querySelector<HTMLElement>('[data-finds-status]');
  const HOLD = 11;
  let at = 0;
  /** Where the playhead is across the window, 0 to 1. */
  let x = 0;
  let stopped = reduced();
  let held = false;
  let taken = false;
  let inGap = false;
  if (nav) nav.hidden = finds.length < 2;
  if (pause && !reduced() && finds.length > 1) pause.hidden = false;

  const place = (): void => {
    const f = finds[at];
    f.style.setProperty('--px', `${(x * 100).toFixed(2)}%`);
    buttons[at]?.style.setProperty('--p', x.toFixed(3));
    const chip = f.querySelector<HTMLElement>('[data-find-chip]');
    if (chip) {
      const t0 = Number(f.dataset.t0);
      const t1 = Number(f.dataset.t1);
      chip.hidden = false;
      chip.textContent = monthShort(Math.round(t0 + x * (t1 - t0)));
      chip.style.left = `${(x * 100).toFixed(2)}%`;
      chip.style.transform = `translate(${x < 0.04 ? '0' : x > 0.96 ? '-100%' : '-50%'}, -50%)`;
    }
    // A soft note as the playhead enters and leaves the months the sentence is about.
    const now = x * 100 >= Number(f.dataset.g0) && x * 100 <= Number(f.dataset.g1);
    if (now !== inGap) {
      inGap = now;
      f.classList.toggle('in-gap', now);
      sound.ui('take');
    }
  };
  // Without script every finding is on the page. With it, only the one on show can be reached.
  const sync = (): void => finds.forEach((f, i) => f.toggleAttribute('inert', i !== at));
  const dock = (): void => {
    // The search field sits exactly on the city's name in the sentence on show.
    const name = finds[at].querySelector<HTMLElement>('[data-find-city]');
    if (!form || !input || !name) return;
    const box = wrap.getBoundingClientRect();
    const r = name.getBoundingClientRect();
    form.style.transform = `translate(${(r.left - box.left).toFixed(1)}px, ${(r.top - box.top).toFixed(1)}px)`;
    form.style.setProperty('--name-w', `${r.width.toFixed(1)}px`);
    form.style.setProperty('--name-h', `${r.height.toFixed(1)}px`);
    form.style.fontSize = getComputedStyle(name).fontSize;
    if (document.activeElement !== input) input.value = finds[at].dataset.findName ?? '';
  };
  /**
   * Each sentence is set as large as its window allows and no larger. It has to clear the
   * time axis above it and its own period below it, whatever the window's shape and however
   * long the sentence is, so the size is measured, never guessed from the window alone.
   */
  const fit = (): void => {
    for (const f of finds) {
      const say = f.querySelector<HTMLElement>('.find__say');
      const foot = f.querySelector<HTMLElement>('.find__foot');
      if (!say || !foot) continue;
      say.style.fontSize = '';
      const cs = getComputedStyle(f);
      const lead = parseFloat(getComputedStyle(say).marginTop) || 0;
      const room = f.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) - foot.offsetHeight - (parseFloat(cs.rowGap) || 0) - lead - 8;
      if (say.offsetHeight <= room) continue;
      let lo = 24;
      let hi = parseFloat(getComputedStyle(say).fontSize);
      for (let i = 0; i < 8 && hi - lo > 0.5; i++) {
        const mid = (lo + hi) / 2;
        say.style.fontSize = `${mid.toFixed(2)}px`;
        if (say.offsetHeight > room) hi = mid;
        else lo = mid;
      }
      say.style.fontSize = `${Math.floor(lo)}px`;
    }
  };
  const show = (n: number): void => {
    const next = ((n % finds.length) + finds.length) % finds.length;
    if (next === at) return;
    const old = finds[at];
    old.classList.remove('is-on', 'in-gap');
    old.classList.add('is-off');
    window.setTimeout(() => old.classList.remove('is-off'), 700);
    finds[next].classList.add('is-on');
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === next)));
    at = next;
    x = 0;
    inGap = false;
    sound.ui('turn');
    place();
    sync();
    dock();
  };
  const setStopped = (on: boolean): void => {
    stopped = on;
    pause?.setAttribute('aria-pressed', String(on));
    if (pauseLabel) pauseLabel.textContent = on ? 'Play' : 'Pause';
    pause?.querySelector('.pp')?.classList.toggle('is-play', on);
  };
  buttons.forEach((b, i) =>
    b.addEventListener('click', () => {
      show(i);
      setStopped(true);
    }),
  );
  pause?.addEventListener('click', () => setStopped(!stopped));

  void ready().then(() => {
    fit();
    wrap.classList.add('is-open');
    sync();
    dock();
    place();
    if (form) form.hidden = false;
    new ResizeObserver(() => {
      fit();
      dock();
    }).observe(wrap);
    if (reduced()) {
      x = 1;
      place();
      return;
    }
    onFrame((dt) => {
      if (stopped || held || taken || document.hidden) return;
      x += dt / HOLD;
      if (x >= 1 && finds.length > 1) show(at + 1);
      else {
        x = Math.min(1, x);
        place();
      }
    });
  });
  wrap.addEventListener('focusin', () => (held = true));
  wrap.addEventListener('focusout', () => (held = false));
  addEventListener('keydown', (e) => {
    if (e.target === input) return;
    if (e.target !== document.body && !wrap.contains(e.target as Node)) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      show(at + (e.key === 'ArrowRight' ? 1 : -1));
      setStopped(true);
    }
  });

  // The pointer takes the playhead for as long as it is over the lines.
  wrap.addEventListener(
    'pointermove',
    (e) => {
      if (e.pointerType !== 'mouse' || (e.target as Element).closest('.finds__nav, .finds__find, .find__foot')) {
        taken = false;
        return;
      }
      taken = true;
      x = clamp(e.clientX / innerWidth, 0, 1);
      place();
    },
    { passive: true },
  );
  wrap.addEventListener('pointerleave', () => (taken = false));

  /* ---------- Into the city: its lines and its name carry over to its page ---------- */
  const leave = (href: string, mine: boolean): void => {
    try {
      if (mine && !reduced()) sessionStorage.setItem('och:arrive', 'lines');
    } catch {}
    if (mine) root.classList.add('is-handing');
    location.href = href;
  };
  wrap.querySelectorAll<HTMLAnchorElement>('[data-find-open]').forEach((a) =>
    a.addEventListener('click', (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      leave(a.href, true);
    }),
  );
  addEventListener('pageshow', (e) => e.persisted && root.classList.remove('is-handing'));

  /* ---------- The city's name is the search field ---------- */
  if (form && input && hits && status) {
    let book: Places | undefined;
    let found: { place: Place; open?: Place }[] = [];
    let sel = 0;
    const choose = (i: number): void => {
      sel = i;
      [...hits.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === sel)));
      input.setAttribute('aria-activedescendant', found[sel] ? `finds-hit-${sel}` : '');
      const row = found[sel];
      if (!row || !book) return;
      const page = row.open && book.pages[row.open.page];
      status.textContent = row.open === row.place ? `${row.place.name}, ${page?.country ?? ''}. Enter opens it.` : page ? `${row.place.name} has no page yet. Enter opens the nearest city that has one, ${page.name}.` : `${row.place.name} has no page yet.`;
    };
    const go = (row: { place: Place; open?: Place } | undefined): void => {
      const page = row?.open && book?.pages[row.open.page];
      if (!page) return;
      // A city whose finding is one of these turns the sentence to it. Any other city opens its page.
      const n = finds.findIndex((f) => f.dataset.find === page.id);
      if (n >= 0 && n !== at) {
        input.blur();
        show(n);
        setStopped(true);
      } else leave(pageUrl(`${page.id}/`), n === at);
    };
    const paint = (): void => {
      const pages = book?.pages ?? [];
      hits.replaceChildren(
        ...found.map((row, i) => {
          const li = document.createElement('li');
          li.id = `finds-hit-${i}`;
          li.setAttribute('role', 'option');
          const name = document.createElement('b');
          name.textContent = row.place.name;
          const where = document.createElement('span');
          where.className = 'label';
          const page = row.open && pages[row.open.page];
          where.textContent = row.open === row.place ? (page?.country ?? '') : page ? `No page yet. Nearest with one: ${page.name}` : 'No page yet';
          const mark = document.createElement('i');
          mark.className = 'go';
          li.append(name, where, mark);
          // Before the field loses focus, so the list is still there to be pressed.
          li.addEventListener('pointerdown', (e) => e.preventDefault());
          li.addEventListener('click', () => go(row));
          li.addEventListener('pointerenter', (e) => e.pointerType === 'mouse' && choose(i));
          return li;
        }),
      );
      const typed = input.value.trim() && input.value !== finds[at].dataset.findName;
      if (typed && !found.length) {
        const li = document.createElement('li');
        li.className = 'none label';
        li.textContent = 'No city by that name here. All cities, below, lists every page.';
        hits.append(li);
        status.textContent = li.textContent;
      }
      input.setAttribute('aria-expanded', String(found.length > 0));
      choose(0);
    };
    input.addEventListener('focus', () => {
      wrap.classList.add('is-finding');
      input.select();
      void loadPlaces().then((b) => (book = b));
    });
    input.addEventListener('blur', () => {
      wrap.classList.remove('is-finding');
      found = [];
      hits.replaceChildren();
      input.setAttribute('aria-expanded', 'false');
      input.value = finds[at].dataset.findName ?? '';
    });
    input.addEventListener('input', () => {
      const places = book?.places ?? [];
      found = match(input.value, places, 4).map((p) => ({ place: p, open: p.page >= 0 ? p : nearestPage(p, places) }));
      paint();
    });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (!found.length) return;
        e.preventDefault();
        choose((sel + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length);
      } else if (e.key === 'Escape') input.blur();
    });
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      go(found[sel]);
    });
  }
}
