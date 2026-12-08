// Readings that turn over (components/Turn.astro). The side turned away is taken out of
// reach, the keyboard is put on the control of the side now showing, and the turn is kept
// as tall as that side.
import { reduced } from './core';

const FLIP = 480;
for (const turn of document.querySelectorAll<HTMLElement>('[data-turn]')) {
  const front = turn.querySelector<HTMLElement>('[data-turn-front]');
  const back = turn.querySelector<HTMLElement>('[data-turn-back]');
  const go = [...turn.querySelectorAll<HTMLButtonElement>('[data-turn-go]')];
  if (!front || !back || go.length < 2) continue;
  const turned = (): boolean => turn.classList.contains('is-turned');
  let show = 0;
  const size = (): void => {
    // Never shorter than the front: a short back leaves the page below where it was.
    turn.style.setProperty('--turn-h', `${turned() ? Math.max(front.offsetHeight, back.offsetHeight) : front.offsetHeight}px`);
    turn.style.setProperty('--turn-axis', `${Math.round(front.offsetHeight / 2)}px`);
  };
  const set = (to: boolean, focus: boolean): void => {
    // Whatever shares the turn's room can hold its own size before the turn changes height.
    turn.dispatchEvent(new CustomEvent('och:turn', { bubbles: true, detail: { turned: to } }));
    turn.classList.toggle('is-turned', to);
    front.inert = to;
    back.inert = !to;
    go[0].setAttribute('aria-expanded', String(to));
    size();
    if (focus) (to ? back : front).querySelector<HTMLButtonElement>('[data-turn-go]')?.focus({ preventScroll: true });
    // Once it has turned, bring the side now showing into the window if part of it is outside.
    if (focus) {
      clearTimeout(show);
      show = window.setTimeout(() => (to ? back : front).scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' }), reduced() ? 0 : FLIP + 20);
    }
  };
  go.forEach((b) => {
    b.hidden = false;
    b.addEventListener('click', () => set(!turned(), true));
  });
  set(false, false);
  new ResizeObserver(size).observe(front);
  new ResizeObserver(size).observe(back);
  // Sizes are in before anything is allowed to move.
  requestAnimationFrame(() => requestAnimationFrame(() => turn.classList.add('is-ready')));
}
