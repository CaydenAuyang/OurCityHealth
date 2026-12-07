// Front door C: the score plays itself once, then it is the visitor's to scrub.
import { monthLong, ready, reduced } from './core';
import { scoreView, type ScoreView } from './score';

const stage = document.querySelector<HTMLElement>('[data-stage]');
if (stage) {
  const scores = [...stage.querySelectorAll<HTMLElement>('[data-score]')];
  const year = stage.querySelector<HTMLElement>('[data-stage-year]');
  const month = stage.querySelector<HTMLElement>('[data-stage-month]');
  const playBtn = stage.querySelector<HTMLButtonElement>('[data-stage-play]');
  const playIcon = playBtn?.querySelector<HTMLElement>('.pp');
  let view: ScoreView | undefined;

  const clock = (t: number | undefined, v: ScoreView): void => {
    const at = t ?? v.t1;
    if (year) year.textContent = String(2000 + Math.floor(at / 12));
    if (month) month.textContent = monthLong(at);
  };
  const setPlaying = (on: boolean): void => {
    playBtn?.setAttribute('aria-pressed', String(on));
    playBtn?.setAttribute('aria-label', on ? 'Pause' : view && view.month !== undefined && view.month < view.t1 ? 'Play' : 'Play again');
    playIcon?.classList.toggle('is-play', !on);
  };
  const play = (): void => {
    if (!view) return;
    const v = view;
    if (v.month === undefined || v.month >= v.t1) v.set(v.t0, { quiet: true });
    setPlaying(true);
    void v.play(18).then(() => {
      if (view !== v) return;
      // At the end the staves go back to their latest sentences.
      if (v.month !== undefined && v.month >= v.t1) v.set(undefined);
      setPlaying(false);
    });
  };

  const open = (id: string, autoplay: boolean): void => {
    view?.pause();
    for (const el of scores) el.hidden = el.dataset.city !== id;
    stage.querySelectorAll<HTMLElement>('[data-stage-name]').forEach((el) => (el.hidden = el.dataset.stageName !== id));
    stage.querySelectorAll<HTMLElement>('[data-stage-open]').forEach((el) => (el.hidden = el.dataset.stageOpen !== id));
    stage.querySelectorAll<HTMLElement>('[data-stage-city]').forEach((el) => el.setAttribute('aria-pressed', String(el.dataset.stageCity === id)));
    const el = scores.find((s) => s.dataset.city === id);
    if (!el) return;
    const v = scoreView(el);
    view = v;
    if (!el.dataset.bound) {
      el.dataset.bound = '';
      el.querySelectorAll<HTMLElement>('.stave').forEach((li, k) => li.style.setProperty('--k', String(k)));
      v.onMonth((t) => view === v && clock(t, v));
      // Taking the playhead by hand stops the performance.
      el.addEventListener('pointerdown', (e) => {
        if (!(e.target as Element).closest('.stave__plot')) return;
        stage.classList.add('is-touched');
        setPlaying(false);
      });
      el.addEventListener('keydown', () => window.setTimeout(() => setPlaying(v.playing), 0));
    }
    v.setActive(v.active);
    void v.load().then(() => {
      if (view !== v) return;
      if (autoplay && !reduced()) {
        v.set(v.t0, { quiet: true });
        play();
      } else {
        v.set(v.t1, { quiet: true });
        setPlaying(false);
      }
    });
    clock(v.month, v);
  };

  // Changing city: the score on show fades, the staves rule themselves in again, and the new city plays from its first month.
  stage.querySelectorAll<HTMLButtonElement>('[data-stage-city]').forEach((b) =>
    b.addEventListener('click', () => {
      const id = b.dataset.stageCity ?? '';
      if (b.getAttribute('aria-pressed') === 'true') return;
      view?.pause();
      stage.querySelectorAll<HTMLElement>('[data-stage-city]').forEach((el) => el.setAttribute('aria-pressed', String(el === b)));
      if (reduced()) return open(id, false);
      stage.classList.remove('is-open');
      window.setTimeout(() => {
        open(id, true);
        // One frame with the new staves closed, so they have something to open from.
        requestAnimationFrame(() => requestAnimationFrame(() => stage.classList.add('is-open')));
      }, 380);
    }),
  );
  playBtn?.addEventListener('click', () => {
    if (!view) return;
    if (view.playing) {
      view.pause();
      setPlaying(false);
    } else play();
  });
  // Stop playing when the stage is scrolled away.
  new IntersectionObserver(
    ([e]) => {
      if (!e.isIntersecting && view?.playing) {
        view.pause();
        setPlaying(false);
      }
    },
    { threshold: 0.2 },
  ).observe(stage);

  const firstId = scores.find((s) => !s.hidden)?.dataset.city ?? scores[0]?.dataset.city ?? '';
  // Lay the page out now; start the music when the type is ready.
  const first = scores.find((s) => s.dataset.city === firstId);
  if (first) {
    const v = scoreView(first);
    v.set(v.t0, { quiet: true });
    clock(v.t0, v);
    void v.load();
  }
  void ready().then(() => {
    stage.classList.add('is-open');
    window.setTimeout(() => open(firstId, true), reduced() ? 0 : 900);
  });
}
