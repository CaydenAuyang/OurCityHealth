// Front door A: turning the night globe, the lens, finding a city, and the dive.
import { Spring, base, clamp, ease, finePointer, lerp, onFrame, pageUrl, ready, reduced, tween } from './core';
import { Globe, elevation, project, type Light, type View } from './globe';

interface LightsFile {
  lights: [number, number, number, number, string][];
  pages: { id: string; name: string; country: string }[];
}
type Win = Window & {
  ochHold?: Promise<unknown>;
  ochDive?: (href: string, at?: { x: number; y: number }) => void;
};

const el = document.querySelector<HTMLElement>('[data-earth]');
const canvas = el?.querySelector<HTMLCanvasElement>('[data-earth-canvas]');
if (el && canvas) {
  const host: HTMLElement = el;
  const globe = new Globe(canvas);
  const still = reduced();
  const lensEl = el.querySelector<HTMLElement>('[data-earth-lens]')!;
  const tag = el.querySelector<HTMLElement>('[data-earth-tag]')!;
  const tagName = tag.querySelector('b')!;
  const tagNote = tag.querySelector('span')!;
  const pins = [...el.querySelectorAll<HTMLAnchorElement>('[data-earth-pin]')];
  const form = el.querySelector<HTMLFormElement>('[data-earth-find]');
  const input = form?.querySelector<HTMLInputElement>('input');
  const hits = form?.querySelector<HTMLElement>('[data-earth-hits]');
  const status = form?.querySelector<HTMLElement>('[data-earth-status]');

  let lights: Light[] = [];
  let pages: LightsFile['pages'] = [];
  let w = 0;
  let h = 0;
  const view: View = { lat: 14, lon: 14, cx: 0, cy: 0, r: 1 };
  let home = { cx: 0, cy: 0, r: 1 };
  let velLon = 0;
  let velLat = 0;
  let idle = true;
  let dragging = false;
  let flying = false;
  let visible = true;
  let hover: Light | undefined;
  const pointer = { x: -999, y: -999, in: false };
  const lx = new Spring(0, 0, 110, 15);
  const ly = new Spring(0, 0, 110, 15);
  const zoom = new Spring(1, 1, 120, 13);

  // A machine that cannot hold the frame rate gets a smaller picture, never a slower one.
  let quality = 1;
  let slow = 0;
  const pixels = (): number => Math.min(devicePixelRatio || 1, w * h > 1.6e6 ? 1.5 : 2) * quality;
  const layout = (): void => {
    w = el.clientWidth;
    h = el.clientHeight;
    const tall = w < 740;
    // The sphere is far larger than the window. Its limb arcs across the top.
    const r = tall ? Math.max(w * 1.3, h * 0.82) : Math.max(w * 0.62, h * 0.96);
    home = { cx: w / 2, cy: h * (tall ? 0.13 : 0.15) + r, r };
    if (!flying) Object.assign(view, home);
    globe.resize(w, h, pixels());
    globe.scale = tall ? 0.8 : 1;
  };
  const focusY = (): number => h * (w < 740 ? 0.36 : 0.46);

  if (!globe.ok) {
    // No WebGL: the still stays, and the city index and the search still open every city.
    el.classList.add('is-still', 'is-open');
  } else {
    layout();
    new ResizeObserver(layout).observe(el);
    new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(el);
  }

  /* ---------- What to load: the image and the lights ---------- */
  const image = new Promise<void>((resolve) => {
    if (!globe.ok) return resolve();
    const big = globe.maxTexture >= 4096 && Math.max(innerWidth, innerHeight) * (devicePixelRatio || 1) > 1100;
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => {
      globe.setImage(img);
      resolve();
    };
    img.onerror = () => resolve();
    img.src = `${base()}globe/night-${big ? 4096 : 2048}.webp`;
  });
  const data = fetch(`${base()}globe/lights.json`)
    .then((r) => r.json() as Promise<LightsFile>)
    .then((f) => {
      pages = f.pages;
      lights = f.lights.map(([lat, lon, size, page, name]) => ({ lat, lon, size, page, name }));
      globe.setLights(lights);
    })
    .catch(() => undefined);
  (window as Win).ochHold = Promise.all([image, data]);

  /* ---------- The frame ---------- */
  let time = 0;
  const frame = (dt: number): void => {
    if (!visible || !globe.ok) return;
    time += dt;
    slow = dt > 0.034 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow > 20 && quality > 0.45) {
      quality = Math.max(0.45, quality * 0.78);
      slow = 0;
      globe.resize(w, h, pixels());
    }
    if (!dragging && !flying) {
      if (idle && !still) view.lon -= 1.6 * dt;
      view.lon += velLon * dt;
      view.lat = clamp(view.lat + velLat * dt, -70, 55);
      const drag = Math.exp(-2.6 * dt);
      velLon *= drag;
      velLat *= drag;
    }
    // The lens trails the pointer and swells when it comes to rest on the globe.
    lx.target = pointer.x;
    ly.target = pointer.y;
    const speed = Math.hypot(lx.v, ly.v);
    zoom.target = pointer.in && !dragging && !flying ? clamp(1.78 - speed / 2600, 1.25, 1.78) : 1;
    lx.step(dt);
    ly.step(dt);
    zoom.step(dt);
    const R = clamp(Math.min(w, h) * 0.15, 86, 150);
    const on = pointer.in && !flying && finePointer();
    globe.lens = { x: lx.x, y: ly.x, r: on || zoom.x > 1.02 ? R : 0, zoom: clamp(zoom.x, 1, 1.95) };
    el.classList.toggle('has-lens', on && !dragging);
    const ring = R * (0.86 + 0.14 * clamp(zoom.x - 1, 0, 1));
    lensEl.style.width = lensEl.style.height = `${(ring * 2).toFixed(1)}px`;
    lensEl.style.transform = `translate3d(${(lx.x - ring).toFixed(1)}px,${(ly.x - ring).toFixed(1)}px,0)`;

    // The light nearest the middle of the lens gets named.
    hover = undefined;
    if (on && !dragging) {
      let best = R * 0.62;
      for (const l of lights) {
        const p = project(l.lat, l.lon, view);
        if (!p.front) continue;
        const d = Math.hypot(p.x - lx.x, p.y - ly.x) - (l.page >= 0 ? 14 : 0);
        if (d < best) {
          best = d;
          hover = l;
        }
      }
    }
    tag.classList.toggle('is-on', Boolean(hover));
    if (hover) {
      tag.classList.toggle('is-page', hover.page >= 0);
      if (tagName.textContent !== hover.name) {
        tagName.textContent = hover.name;
        tagNote.textContent = hover.page >= 0 ? `${pages[hover.page]?.country ?? ''} · Open` : 'No page yet';
      }
      const left = lx.x + ring + 18 + tag.offsetWidth > w;
      tag.style.transform = `translate3d(${(left ? lx.x - ring - 18 - tag.offsetWidth : lx.x + ring + 18).toFixed(1)}px,${(ly.x - 22).toFixed(1)}px,0)`;
    }
    // Names that ride on the globe.
    for (const pin of pins) {
      const p = project(Number(pin.dataset.lat), Number(pin.dataset.lon), view);
      const show = p.front && p.y > 70 && p.y < h * 0.9 && !flying;
      pin.hidden = !show;
      if (show) pin.style.transform = `translate3d(${p.x.toFixed(1)}px,${p.y.toFixed(1)}px,0)`;
    }
    globe.draw(view, time);
  };

  /* ---------- Turning it ---------- */
  let last = { x: 0, y: 0, t: 0 };
  let moved = 0;
  const degPerPx = (): number => 62 / view.r;
  canvas.addEventListener('pointerdown', (e) => {
    if (flying) return;
    dragging = true;
    idle = false;
    moved = 0;
    velLon = velLat = 0;
    last = { x: e.clientX, y: e.clientY, t: performance.now() };
    canvas.setPointerCapture(e.pointerId);
    el.classList.add('is-dragging');
  });
  canvas.addEventListener('pointermove', (e) => {
    const r = el.getBoundingClientRect();
    pointer.x = e.clientX - r.left;
    pointer.y = e.clientY - r.top;
    if (!pointer.in && e.pointerType === 'mouse') {
      lx.x = pointer.x;
      ly.x = pointer.y;
    }
    pointer.in = e.pointerType === 'mouse';
    if (!dragging) return;
    const now = performance.now();
    const dx = e.clientX - last.x;
    const dy = e.clientY - last.y;
    const dt = Math.max(8, now - last.t) / 1000;
    moved += Math.abs(dx) + Math.abs(dy);
    const k = degPerPx();
    view.lon -= dx * k;
    view.lat = clamp(view.lat + dy * k, -70, 55);
    velLon = lerp(velLon, (-dx * k) / dt, 0.5);
    velLat = lerp(velLat, (dy * k) / dt, 0.5);
    last = { x: e.clientX, y: e.clientY, t: now };
  });
  const release = (e: PointerEvent): void => {
    if (!dragging) return;
    dragging = false;
    el.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    if (performance.now() - last.t > 120) velLon = velLat = 0;
    if (moved > 8) return;
    // A press without a drag chooses: the named light on a desktop, the nearest page light under a finger.
    const r = el.getBoundingClientRect();
    const px = e.clientX - r.left;
    const py = e.clientY - r.top;
    let pick = hover && hover.page >= 0 ? hover : undefined;
    if (!pick) {
      let best = e.pointerType === 'mouse' ? 26 : 40;
      for (const l of lights) {
        if (l.page < 0) continue;
        const p = project(l.lat, l.lon, view);
        const d = Math.hypot(p.x - px, p.y - py);
        if (p.front && d < best) {
          best = d;
          pick = l;
        }
      }
    }
    if (pick) dive(pick);
  };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('pointerleave', () => (pointer.in = false));
  el.addEventListener('keydown', (e) => {
    if (e.target !== el || flying) return;
    const step = e.shiftKey ? 24 : 8;
    if (e.key === 'ArrowLeft') view.lon -= step;
    else if (e.key === 'ArrowRight') view.lon += step;
    else if (e.key === 'ArrowUp') view.lat = clamp(view.lat + step, -70, 55);
    else if (e.key === 'ArrowDown') view.lat = clamp(view.lat - step, -70, 55);
    else return;
    idle = false;
    e.preventDefault();
  });

  /* ---------- The dive: turn to the city, fall towards its light, and go through it ---------- */
  function dive(l: Light): void {
    const page = pages[l.page];
    if (!page || flying) return;
    const href = pageUrl(`${page.id}/`);
    const go = (window as Win).ochDive;
    if (still || !globe.ok || !go) {
      location.href = href;
      return;
    }
    flying = true;
    idle = false;
    host.classList.add('is-diving');
    const link = document.createElement('link');
    link.rel = 'prefetch';
    link.href = href;
    document.head.append(link);
    const fx = w / 2;
    const fy = focusY();
    const from = { lat: view.lat, lon: view.lon };
    const toLat = clamp(l.lat - elevation(fy, view), -80, 80);
    const dLon = ((((l.lon - from.lon) % 360) + 540) % 360) - 180;
    const far = Math.min(1, (Math.abs(dLon) + Math.abs(toLat - from.lat)) / 90);
    void tween(
      650 + far * 750,
      (v) => {
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, toLat, v);
      },
      ease.io,
    ).done.then(() => {
      window.setTimeout(() => go(href, { x: fx, y: fy }), 260);
      void tween(
        1150,
        (v) => {
          const s = 1 + v * 2.4;
          view.r = home.r * s;
          view.cx = fx - (fx - home.cx) * s;
          view.cy = fy - (fy - home.cy) * s;
          globe.gain = 1 + v * 0.9;
        },
        ease.in,
      );
    });
  }
  // The names on the globe dive the same way.
  pins.forEach((pin) =>
    pin.addEventListener('click', (e) => {
      const l = lights.find((x) => x.page >= 0 && pages[x.page]?.id === pin.dataset.earthPin);
      if (!l || e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      e.stopPropagation();
      dive(l);
    }),
  );
  addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    flying = false;
    globe.gain = 1;
    el.classList.remove('is-diving');
    layout();
  });

  /* ---------- Find a city ---------- */
  if (form && input && hits) {
    form.hidden = false;
    let found: Light[] = [];
    let sel = 0;
    const paint = (): void => {
      hits.replaceChildren(
        ...found.map((l, i) => {
          const li = document.createElement('li');
          const b = document.createElement('button');
          b.type = 'button';
          b.setAttribute('aria-selected', String(i === sel));
          const name = document.createElement('b');
          name.textContent = l.name;
          const where = document.createElement('span');
          where.className = 'label';
          where.textContent = pages[l.page]?.country ?? '';
          b.append(name, where);
          b.addEventListener('click', () => dive(l));
          b.addEventListener('pointerenter', () => turnTo(l));
          li.append(b);
          return li;
        }),
      );
      const q = input.value.trim();
      if (q && !found.length) {
        const li = document.createElement('li');
        li.className = 'none';
        li.textContent = 'No page for that city yet. Open Cities for the full list.';
        hits.append(li);
      }
      if (status) status.textContent = q ? (found.length ? `${found.length} found. ${found[sel]?.name} selected.` : 'No page for that city yet.') : '';
    };
    // Turn the globe to show a city without opening it.
    let turning: { stop(): void } | undefined;
    const turnTo = (l: Light): void => {
      if (flying || !globe.ok || still) return;
      idle = false;
      turning?.stop();
      const from = { lat: view.lat, lon: view.lon };
      const toLat = clamp(l.lat - elevation(focusY(), view), -70, 55);
      const dLon = ((((l.lon - from.lon) % 360) + 540) % 360) - 180;
      turning = tween(
        900,
        (v) => {
          if (flying || dragging) return;
          view.lon = from.lon + dLon * v;
          view.lat = lerp(from.lat, toLat, v);
        },
        ease.io,
      );
    };
    const norm = (s: string): string =>
      s
        .normalize('NFD')
        .replace(/[̀-ͯ]/g, '')
        .toLowerCase();
    input.addEventListener('input', () => {
      const q = norm(input.value.trim());
      const withPage = lights.filter((l) => l.page >= 0);
      found = q ? [...withPage.filter((l) => norm(l.name).startsWith(q)), ...withPage.filter((l) => !norm(l.name).startsWith(q) && norm(l.name).includes(q))].slice(0, 5) : [];
      sel = 0;
      paint();
      if (found[0]) turnTo(found[0]);
    });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (!found.length) return;
        e.preventDefault();
        sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length;
        paint();
        turnTo(found[sel]);
      } else if (e.key === 'Escape') {
        input.value = '';
        found = [];
        paint();
      }
    });
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      if (found[sel]) dive(found[sel]);
    });
  }

  /* ---------- Begin ---------- */
  void ready().then(() => {
    el.classList.add('is-open');
    if (!globe.ok) return;
    el.classList.add('is-live');
    void tween(1400, (v) => (globe.ready = v), ease.out);
    if (still) globe.ready = 1;
  });
  if (globe.ok) onFrame(frame);
}
