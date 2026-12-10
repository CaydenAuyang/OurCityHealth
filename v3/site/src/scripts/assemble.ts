// The Methods page's stave that assembles itself (components/Assemble.astro). Each step's part of
// the drawing is drawn as far as that step has been scrolled through: --pN runs from 0 when the
// step's top reaches two thirds of the way down the window to 1 when it reaches a third of the way.
// Scrolling back takes it out again, so the drawing always matches the words being read. With
// reduced motion each part is simply in or out. Nothing runs between scrolls.
import { clamp, reduced } from './core';

const root = document.querySelector<HTMLElement>('[data-asm]');
if (root) {
  const steps = [...root.querySelectorAll<HTMLElement>('[data-step]')];
  let asked = false;
  const read = (): void => {
    asked = false;
    const vh = window.innerHeight || 1;
    // On a phone the drawing is pinned over the top of the window, so the words are read lower down.
    const pinned = root.querySelector<HTMLElement>('figure')?.getBoundingClientRect();
    // Before it pins, the drawing can still be below the window: its foot is then held to half
    // way down, so a step below it never counts as read.
    const top = pinned && pinned.width > root.clientWidth * 0.8 ? clamp(pinned.bottom, 0, vh * 0.5) : 0;
    const from = top + (vh - top) * 0.66;
    const to = top + (vh - top) * 0.33;
    for (const s of steps) {
      const y = s.getBoundingClientRect().top;
      let p = clamp((from - y) / (from - to), 0, 1);
      if (reduced()) p = p > 0.5 ? 1 : 0;
      root.style.setProperty(`--p${s.dataset.step}`, p.toFixed(3));
    }
  };
  const ask = (): void => {
    if (asked) return;
    asked = true;
    requestAnimationFrame(read);
  };
  addEventListener('scroll', ask, { passive: true });
  addEventListener('resize', ask);
  read();
}
