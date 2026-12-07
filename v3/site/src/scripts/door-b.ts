// Front door B: the findings turn, city by city. The pointer lights the lines behind
// the words and says which month it is over.
import { clamp, monthShort, onFrame, ready, reduced } from './core';

const wrap = document.querySelector<HTMLElement>('[data-finds]');
if (wrap) {
  const finds = [...wrap.querySelectorAll<HTMLElement>('[data-find]')];
  const nav = wrap.querySelector<HTMLElement>('[data-finds-nav]');
  const buttons = [...wrap.querySelectorAll<HTMLButtonElement>('[data-find-go]')];
  const HOLD = 9;
  let at = 0;
  let clock = 0;
  let held = false;
  if (nav) nav.hidden = finds.length < 2;

  const show = (n: number): void => {
    const next = ((n % finds.length) + finds.length) % finds.length;
    if (next === at) return;
    const old = finds[at];
    old.classList.remove('is-on');
    old.classList.add('is-off');
    window.setTimeout(() => old.classList.remove('is-off'), 900);
    finds[next].classList.add('is-on');
    buttons.forEach((b, i) => {
      b.setAttribute('aria-pressed', String(i === next));
      b.style.setProperty('--p', '0');
    });
    at = next;
    clock = 0;
  };
  buttons.forEach((b, i) =>
    b.addEventListener('click', () => {
      show(i);
      held = true;
    }),
  );
  // Without script every finding is on the page. With it, only the one on show can be reached.
  const sync = (): void => finds.forEach((f, i) => f.toggleAttribute('inert', i !== at));

  void ready().then(() => {
    sync();
    if (reduced() || finds.length < 2) return;
    onFrame((dt) => {
      if (held || document.hidden) return;
      clock += dt;
      buttons[at]?.style.setProperty('--p', clamp(clock / HOLD, 0, 1).toFixed(3));
      if (clock >= HOLD) {
        show(at + 1);
        sync();
      }
    });
  });
  wrap.addEventListener('click', () => window.setTimeout(sync, 0));
  wrap.addEventListener('pointerenter', () => (held = true));
  wrap.addEventListener('pointerleave', () => (held = false));
  wrap.addEventListener('focusin', () => (held = true));
  wrap.addEventListener('focusout', () => (held = false));
  addEventListener('keydown', (e) => {
    if (e.target !== document.body && !wrap.contains(e.target as Node)) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      show(at + (e.key === 'ArrowRight' ? 1 : -1));
      sync();
      held = true;
    }
  });

  // The pointer lights the lines and reads the month off the axis.
  wrap.addEventListener(
    'pointermove',
    (e) => {
      const f = finds[at];
      const lines = f.querySelector<HTMLElement>('.strip');
      const chip = f.querySelector<HTMLElement>('[data-find-chip]');
      if (!lines) return;
      const r = lines.getBoundingClientRect();
      lines.style.setProperty('--mx', `${(e.clientX - r.left).toFixed(0)}px`);
      lines.style.setProperty('--my', `${(e.clientY - r.top).toFixed(0)}px`);
      if (chip) {
        const t0 = Number(f.dataset.t0);
        const t1 = Number(f.dataset.t1);
        const frac = clamp(e.clientX / innerWidth, 0, 1);
        chip.hidden = false;
        chip.textContent = monthShort(Math.round(t0 + frac * (t1 - t0)));
        chip.style.left = `${(frac * 100).toFixed(2)}%`;
        chip.style.transform = `translate(${frac < 0.05 ? '0' : frac > 0.95 ? '-100%' : '-50%'}, -50%)`;
      }
    },
    { passive: true },
  );
  wrap.addEventListener('pointerleave', () => {
    for (const f of finds) {
      f.querySelector<HTMLElement>('.strip')?.style.removeProperty('--mx');
      const chip = f.querySelector<HTMLElement>('[data-find-chip]');
      if (chip) chip.hidden = true;
    }
  });
}
