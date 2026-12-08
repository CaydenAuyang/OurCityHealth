// A city page: the score's playhead, and the arrival from a front door.
import { afterPaint, reduced } from './core';
import { scoreView } from './score';

const el = document.querySelector<HTMLElement>('[data-score]');
if (el) scoreView(el);

const root = document.documentElement;
if (root.dataset.arrive === 'dive') {
  if (reduced()) delete root.dataset.arrive;
  // After first paint, so the page is already there under the light.
  else void afterPaint().then(() => import('./arrive').then((m) => m.arrive()));
}
