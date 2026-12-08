// Reveals tied to the scroll, never to a clock. Each target gets --d, from 0 when its top
// meets the foot of the window to 1 when it has risen `span` of the way up. It only ever
// grows, and at 1 the target is marked whole (`is-in`) and left alone.
import { clamp, reduced } from './core';

export function scrollReveal(targets: HTMLElement[], span = 0.45): void {
  if (reduced() || !targets.length) {
    targets.forEach((el) => el.classList.add('is-in'));
    return;
  }
  const far = new Map<HTMLElement, number>(targets.map((el) => [el, 0]));
  let asked = false;
  const read = (): void => {
    asked = false;
    const vh = window.innerHeight || 1;
    for (const [el, was] of far) {
      const p = clamp((vh - el.getBoundingClientRect().top) / (vh * span), 0, 1);
      if (p <= was) continue;
      el.style.setProperty('--d', p.toFixed(4));
      if (p >= 1) {
        el.classList.add('is-in');
        far.delete(el);
      } else far.set(el, p);
    }
    if (!far.size) {
      removeEventListener('scroll', ask);
      removeEventListener('resize', ask);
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
