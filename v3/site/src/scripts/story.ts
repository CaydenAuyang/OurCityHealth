// "How to read a city": the scroll position draws each voice in turn, then the gaps.
import { clamp, ease, reduced } from './core';

const story = document.querySelector<HTMLElement>('[data-story]');
if (story && !reduced()) {
  const ids = (story.dataset.steps ?? '').split(' ').filter(Boolean);
  const items = [...story.querySelectorAll<HTMLElement>('[data-step]')];
  const voice = (id: string): HTMLElement | null => story.querySelector<HTMLElement>(`.story__voice--${id}`);
  const field = story.querySelector<HTMLElement>('.story__field');
  const area = story.querySelector<HTMLElement>('.story__area');
  let on = -1;
  story.classList.add('is-live');

  const update = (): void => {
    const r = story.getBoundingClientRect();
    const span = r.height - innerHeight;
    if (span <= 0) return;
    const p = clamp(-r.top / span, 0, 1) * ids.length;
    const step = Math.min(ids.length - 1, Math.floor(p));
    if (step !== on) {
      items.forEach((li, i) => {
        li.classList.toggle('is-on', i === step);
        li.classList.toggle('was-on', i < step);
      });
      on = step;
    }
    ids.forEach((id, i) => {
      // A step's drawing takes the first seven tenths of its stretch of scroll.
      const d = clamp((p - i) / 0.7, 0, 1);
      const el = voice(id);
      if (el) {
        el.style.setProperty('--d', d.toFixed(4));
        el.style.setProperty('--pen', d > 0 && d < 1 ? '0.7' : '0');
      }
      if (id === 'gap') field?.style.setProperty('--gap', d.toFixed(3));
      // The last step: this stave takes its place among the city's others.
      if (id === 'all') area?.style.setProperty('--all', ease.io(d).toFixed(4));
    });
  };
  let queued = false;
  const queue = (): void => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      update();
    });
  };
  addEventListener('scroll', queue, { passive: true });
  addEventListener('resize', queue);
  update();
}
