// The playhead: point at any stave (or focus it and use the arrow keys) and one
// line runs through every stave at the same month, like a cursor in a score.
// Also draws each stave in when it scrolls into view.
interface VoiceData {
  id: string;
  label: string;
  unit: string;
  scale: number;
  decimals: number;
  smoothed: boolean;
  pts: [number, number, number][];
}
interface StaveData {
  t0: number;
  t1: number;
  voices: VoiceData[];
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monthLabel = (t: number) => `${MONTHS[((t % 12) + 12) % 12]} ${2000 + Math.floor(t / 12)}`;
const fmt = (v: number, d: number) => {
  const dec = d >= 0 ? d : Math.abs(v) >= 100 ? 0 : 1;
  return v.toLocaleString('en-GB', { minimumFractionDigits: dec, maximumFractionDigits: dec });
};

const score = document.querySelector<HTMLElement>('[data-score]');
if (score) {
  const staves = [...score.querySelectorAll<HTMLElement>('[data-stave]')].map((el) => ({
    el,
    data: JSON.parse(el.querySelector('script')!.textContent!) as StaveData,
    cursor: el.querySelector<HTMLElement>('.stave__cursor')!,
    readout: el.querySelector<HTMLElement>('.stave__readout')!,
  }));
  const chip = score.querySelector<HTMLElement>('[data-playhead-chip]');
  let t: number | undefined;

  const nearest = (v: VoiceData, at: number) => {
    let best: [number, number, number] | undefined;
    for (const p of v.pts) if (!best || Math.abs(p[0] - at) < Math.abs(best[0] - at)) best = p;
    return best && Math.abs(best[0] - at) <= 6 ? best : undefined;
  };

  const show = (at: number, active?: HTMLElement) => {
    t = at;
    for (const s of staves) {
      const x = ((at - s.data.t0) / (s.data.t1 - s.data.t0)) * 100;
      s.cursor.style.left = `${x}%`;
      s.cursor.hidden = false;
      if (s.el !== active) {
        s.readout.hidden = true;
        continue;
      }
      s.readout.replaceChildren();
      const head = document.createElement('strong');
      head.textContent = monthLabel(at);
      s.readout.append(head);
      for (const v of s.data.voices) {
        const p = nearest(v, at);
        const row = document.createElement('span');
        row.className = `r r--${v.id}`;
        const val = document.createElement('b');
        val.textContent = p ? `${fmt(p[1] * v.scale, v.decimals)}${v.unit}` : 'no figure';
        row.append(val, ` ${v.label}`);
        s.readout.append(row);
      }
      if (s.data.voices.some((v) => v.smoothed)) {
        const note = document.createElement('small');
        note.textContent = s.data.voices.every((v) => v.smoothed) ? 'Averages of the 12 months to this month' : 'News and search: averages of the 12 months to this month';
        s.readout.append(note);
      }
      s.readout.style.left = `${Math.max(12, Math.min(88, x))}%`;
      s.readout.hidden = false;
    }
    if (chip) {
      const s0 = staves[0].data;
      chip.textContent = monthLabel(at);
      chip.style.left = `${((at - s0.t0) / (s0.t1 - s0.t0)) * 100}%`;
      chip.hidden = false;
    }
  };

  const hide = () => {
    t = undefined;
    for (const s of staves) {
      s.cursor.hidden = true;
      s.readout.hidden = true;
    }
    if (chip) chip.hidden = true;
  };

  for (const s of staves) {
    const { t0, t1 } = s.data;
    s.el.addEventListener('pointermove', (e) => {
      const r = s.el.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      show(Math.round(t0 + f * (t1 - t0)), s.el);
    });
    s.el.addEventListener('pointerleave', () => {
      if (document.activeElement !== s.el) hide();
    });
    s.el.addEventListener('focus', () => show(t ?? t1, s.el));
    s.el.addEventListener('blur', hide);
    s.el.addEventListener('keydown', (e) => {
      const step = e.shiftKey ? 12 : 1;
      let next = t ?? t1;
      if (e.key === 'ArrowLeft') next -= step;
      else if (e.key === 'ArrowRight') next += step;
      else if (e.key === 'Home') next = t0;
      else if (e.key === 'End') next = t1;
      else if (e.key === 'Escape') return hide();
      else return;
      e.preventDefault();
      show(Math.max(t0, Math.min(t1, next)), s.el);
    });
  }
}

// Draw-in on first view. Without script, or with reduced motion, everything is simply there.
const targets = document.querySelectorAll<HTMLElement>('[data-reveal]');
if ('IntersectionObserver' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const io = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        e.target.classList.add('is-in');
        io.unobserve(e.target);
      }
    },
    { rootMargin: '0px 0px -12% 0px' },
  );
  targets.forEach((el) => io.observe(el));
} else {
  targets.forEach((el) => el.classList.add('is-in'));
}
