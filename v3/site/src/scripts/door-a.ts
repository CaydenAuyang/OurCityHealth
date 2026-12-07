// Front door A: the night globe, the three lines that run from the headline to a city,
// the lens, finding a city by name, and the fall through a city's light.
import { sound } from './audio';
import { Spring, base, clamp, ease, finePointer, lerp, onFrame, pageUrl, reduced, tween } from './core';
import { loadPlaces, match, nearestPage, type PageRef, type Place } from './find';
import { Globe, elevation, project, type View } from './globe';

const el = document.querySelector<HTMLElement>('[data-earth]');
const canvas = el?.querySelector<HTMLCanvasElement>('[data-earth-canvas]');
if (el && canvas) {
  const host: HTMLElement = el;
  const globe = new Globe(canvas);
  const still = reduced();
  const q = <T extends Element>(s: string): T => host.querySelector<T>(s)!;
  const VOICES = ['official', 'news', 'search'];
  const lensEl = q<HTMLElement>('[data-earth-lens]');
  const tag = q<HTMLAnchorElement>('[data-earth-tag]');
  const tagName = q<HTMLElement>('[data-earth-tag-name]');
  const tagWhere = q<HTMLElement>('[data-earth-tag-where]');
  const note = q<HTMLElement>('[data-earth-note]');
  const form = q<HTMLFormElement>('[data-earth-find]');
  const inRow = q<HTMLElement>('[data-earth-in]');
  const input = q<HTMLInputElement>('#earth-find');
  const hits = q<HTMLElement>('[data-earth-hits]');
  const status = q<HTMLElement>('[data-earth-status]');
  const ties = VOICES.map((v) => q<SVGPathElement>(`[data-tie="${v}"]`));
  const lineEls = VOICES.map((v) => q<HTMLElement>(`[data-earth-line="${v}"]`));
  // A zero-size box in each headline line marks its baseline, which is where its rule sits.
  const probes = lineEls.map((s) => {
    const i = document.createElement('i');
    i.className = 'v__base';
    s.append(i);
    return i;
  });

  let lights: Place[] = [];
  let pages: PageRef[] = [];
  let w = 0;
  let h = 0;
  const view: View = { lat: 30, lon: 2, cx: 0, cy: 0, r: 1 };
  let home = { cx: 0, cy: 0, r: 1 };
  let velLon = 0;
  let velLat = 0;
  let idle = true;
  let dragging = false;
  let flying = false;
  let visible = true;
  let hover: Place | undefined;
  /** The city the three lines run to, and one the visitor asked for by name. */
  let tie: Place | undefined;
  let asked: Place | undefined;
  let anchors: { x: number; y: number }[] = [];
  let words = { right: 0, top: 0 };
  let tiesOk = false;
  const pointer = { x: -999, y: -999, in: false };
  const lx = new Spring(0, 0, 110, 15);
  const ly = new Spring(0, 0, 110, 15);
  const lr = new Spring(0, 0, 150, 19);
  const zoom = new Spring(1, 1, 120, 13);
  const ex = new Spring(0, 0, 60, 13);
  const ey = new Spring(0, 0, 60, 13);
  const ext = new Spring(0, 0, 38, 11);

  // A machine that cannot hold the frame rate gets a smaller picture, never a slower one.
  let quality = 1;
  let slow = 0;
  const pixels = (): number => Math.min(devicePixelRatio || 1, w * h > 1.6e6 ? 1.5 : 2) * quality;
  const tall = (): boolean => w < 740;
  const measure = (): void => {
    const box = host.getBoundingClientRect();
    anchors = lineEls.map((s, i) => {
      const r = s.getBoundingClientRect();
      const size = parseFloat(getComputedStyle(s).fontSize);
      return { x: r.right - box.left + size * 0.1, y: probes[i].getBoundingClientRect().bottom - box.top + size * 0.1 };
    });
    const f = form.getBoundingClientRect();
    words = { right: f.right - box.left, top: (lineEls[0]?.getBoundingClientRect().top ?? f.top) - box.top };
  };
  const layout = (): void => {
    w = host.clientWidth;
    h = host.clientHeight;
    // The sphere is far larger than the window. Its limb arcs across the top.
    const r = tall() ? Math.max(w * 1.3, h * 0.82) : Math.max(w * 0.62, h * 0.96);
    home = { cx: w / 2, cy: h * (tall() ? 0.13 : 0.15) + r, r };
    if (!flying) Object.assign(view, home);
    globe.resize(w, h, pixels());
    globe.scale = tall() ? 0.8 : 1;
    measure();
  };
  const focusY = (): number => h * (tall() ? 0.3 : 0.4);
  const focusX = (): number => w * (tall() ? 0.5 : 0.6);

  /* ---------- Loading. The rules under the headline draw as the Earth arrives. ---------- */
  const parts = { fonts: 0, lights: 0, image: 0 };
  const progress = (): void => host.style.setProperty('--load', (parts.fonts * 0.15 + parts.lights * 0.2 + parts.image * 0.65).toFixed(3));
  progress();
  host.classList.add('is-open');
  inRow.hidden = false;
  if (!globe.ok) {
    // No WebGL: the still stays, and the search and the city index open every city.
    host.classList.add('is-still');
    parts.image = 1;
  } else {
    layout();
    new ResizeObserver(layout).observe(host);
    new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(host);
  }
  void document.fonts.ready.then(() => {
    parts.fonts = 1;
    progress();
    // The headline has risen into place by now, so its line ends can be read.
    window.setTimeout(
      () => {
        measure();
        tiesOk = true;
      },
      still ? 0 : 1500,
    );
  });
  const image = (async (): Promise<void> => {
    if (!globe.ok) return;
    const big = globe.maxTexture >= 4096 && Math.max(innerWidth, innerHeight) * (devicePixelRatio || 1) > 1100;
    const url = `${base()}globe/night-${big ? 4096 : 2048}.webp`;
    try {
      const res = await fetch(url);
      const total = Number(res.headers.get('content-length')) || 0;
      const reader = res.body?.getReader();
      if (!res.ok || !reader || !total) throw new Error('no stream');
      const chunks: Uint8Array[] = [];
      let got = 0;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value);
        got += value.length;
        parts.image = Math.min(0.98, got / total);
        progress();
      }
      globe.setImage(await createImageBitmap(new Blob(chunks as BlobPart[], { type: 'image/webp' })));
    } catch {
      await new Promise<void>((resolve) => {
        const img = new Image();
        img.decoding = 'async';
        img.onload = () => {
          globe.setImage(img);
          resolve();
        };
        img.onerror = () => resolve();
        img.src = url;
      });
    }
    parts.image = 1;
    progress();
  })();
  const data = loadPlaces()
    .then((f) => {
      pages = f.pages;
      lights = f.places;
      globe.setLights(lights);
    })
    .catch(() => undefined)
    .then(() => {
      parts.lights = 1;
      progress();
    });
  void Promise.all([image, data]).then(() => {
    if (!globe.ok) return;
    host.classList.add('is-live');
    if (still) globe.ready = 1;
    else void tween(1500, (v) => (globe.ready = v), ease.out);
  });

  /* ---------- The frame ---------- */
  // A place the lines may run to: on the near side, clear of the words and the edges.
  const usable = (p: { x: number; y: number; front: boolean }, slack = 0): boolean =>
    p.front && p.x > w * 0.07 - slack && p.x < w * 0.95 + slack && p.y > 96 - slack && p.y < (p.x < words.right + 30 ? words.top - 46 : h * 0.8) + slack;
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
      if (idle && !still) view.lon -= 1.5 * dt;
      view.lon += velLon * dt;
      view.lat = clamp(view.lat + velLat * dt, -70, 55);
      const drag = Math.exp(-2.6 * dt);
      velLon *= drag;
      velLat *= drag;
    }

    // The lens trails the pointer. Over a light it opens into glass; over dark sea it is only a small ring.
    lx.target = pointer.x;
    ly.target = pointer.y;
    lx.step(dt);
    ly.step(dt);
    const R = clamp(Math.min(w, h) * 0.15, 86, 150);
    const on = pointer.in && !flying && finePointer();
    hover = undefined;
    let near = false;
    if (on && !dragging) {
      let best = R * 0.62;
      for (const l of lights) {
        const p = project(l.lat, l.lon, view);
        if (!p.front) continue;
        const d = Math.hypot(p.x - lx.x, p.y - ly.x);
        if (d < R * 0.95) near = true;
        if (d - (l.page >= 0 ? 16 : 0) < best) {
          best = d - (l.page >= 0 ? 16 : 0);
          hover = l;
        }
      }
    }
    const speed = Math.hypot(lx.v, ly.v);
    zoom.target = near ? clamp(1.78 - speed / 2600, 1.25, 1.78) : 1;
    lr.target = on && !dragging ? (near ? R : 9) : 0;
    zoom.step(dt);
    lr.step(dt);
    const ring = Math.max(0, lr.x);
    globe.lens = { x: lx.x, y: ly.x, r: ring > 12 ? ring : 0, zoom: clamp(zoom.x, 1, 1.95) };
    lensEl.style.opacity = ring > 1 ? '1' : '0';
    lensEl.style.width = lensEl.style.height = `${(ring * 2).toFixed(1)}px`;
    lensEl.style.transform = `translate3d(${(lx.x - ring).toFixed(1)}px,${(ly.x - ring).toFixed(1)}px,0)`;
    const bare = Boolean(hover && hover.page < 0);
    note.classList.toggle('is-on', bare);
    if (hover && bare) {
      if (note.dataset.for !== hover.name) {
        note.dataset.for = hover.name;
        note.textContent = `${hover.name}. No page yet`;
      }
      note.style.transform = `translate3d(${(lx.x + ring + 14).toFixed(1)}px,${(ly.x - 9).toFixed(1)}px,0)`;
    }

    // Which city the three lines run to: the one under the lens, the one asked for by name,
    // or else the lit page nearest the middle of the globe, kept until it turns out of reach.
    let next = tie;
    if (!flying) {
      const pick = asked ?? (hover && hover.page >= 0 ? hover : undefined);
      if (pick && usable(project(pick.lat, pick.lon, view), 40)) next = pick;
      else if (!next || !usable(project(next.lat, next.lon, view), 24)) {
        next = undefined;
        let best = Infinity;
        for (const l of lights) {
          if (l.page < 0) continue;
          const p = project(l.lat, l.lon, view);
          if (!usable(p)) continue;
          const d = Math.hypot(p.x - focusX(), (p.y - focusY()) * 1.4);
          if (d < best) {
            best = d;
            next = l;
          }
        }
      }
    }
    if (next !== tie) {
      tie = next;
      const page = tie && pages[tie.page];
      tag.hidden = !page;
      if (tie && page) {
        tagName.textContent = tie.name;
        tagWhere.textContent = page.country ? `${page.country} · ` : '';
        tag.href = pageUrl(`${page.id}/`);
        sound.ui('take');
      }
    }
    const end = tie && project(tie.lat, tie.lon, view);
    if (end) {
      if (ext.x < 0.02) {
        ex.x = end.x;
        ey.x = end.y;
      }
      ex.target = end.x;
      ey.target = end.y;
    }
    ext.target = end && tiesOk ? 1 : 0;
    ex.step(dt);
    ey.step(dt);
    ext.step(dt);
    const e = clamp(ext.x, 0, 1);
    ties.forEach((path, i) => {
      const a = anchors[i];
      if (!a || e < 0.01) return path.setAttribute('d', '');
      const tx = lerp(a.x, ex.x, e);
      const ty = lerp(a.y, ey.x + 13, e);
      const out = Math.max(70, Math.abs(tx - a.x) * 0.5) * e;
      const up = Math.max(46, (a.y - ty) * 0.55) * e;
      path.setAttribute('d', `M${a.x.toFixed(1)} ${a.y.toFixed(1)}C${(a.x + out).toFixed(1)} ${a.y.toFixed(1)} ${tx.toFixed(1)} ${(ty + up).toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}`);
    });
    tag.classList.toggle('is-on', e > 0.6 && !flying);
    if (end) {
      const off = hover === tie ? ring + 16 : 20;
      const left = ex.x + off + tag.offsetWidth > w - 12;
      tag.style.transform = `translate3d(${(left ? ex.x - off - tag.offsetWidth : ex.x + off).toFixed(1)}px,${(ey.x - tag.offsetHeight * 0.42).toFixed(1)}px,0)`;
    }
    globe.draw(view, time);
  };

  /* ---------- Turning it ---------- */
  let last = { x: 0, y: 0, t: 0 };
  let moved = 0;
  const used = (): void => host.classList.add('is-used');
  const degPerPx = (): number => 62 / view.r;
  canvas.addEventListener('pointerdown', (e) => {
    if (flying) return;
    dragging = true;
    idle = false;
    moved = 0;
    velLon = velLat = 0;
    last = { x: e.clientX, y: e.clientY, t: performance.now() };
    canvas.setPointerCapture(e.pointerId);
    host.classList.add('is-dragging');
  });
  canvas.addEventListener('pointermove', (e) => {
    const r = host.getBoundingClientRect();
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
    if (moved > 8) used();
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
    host.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    if (performance.now() - last.t > 120) velLon = velLat = 0;
    if (moved > 8) return;
    // A press without a drag chooses: the light under the lens, or the nearest ringed light under a finger.
    const r = host.getBoundingClientRect();
    const px = e.clientX - r.left;
    const py = e.clientY - r.top;
    let pick = hover && hover.page >= 0 ? hover : undefined;
    if (!pick) {
      let best = e.pointerType === 'mouse' ? 26 : 44;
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
  host.addEventListener('keydown', (e) => {
    if (e.target !== host || flying) return;
    const step = e.shiftKey ? 24 : 8;
    if (e.key === 'ArrowLeft') view.lon -= step;
    else if (e.key === 'ArrowRight') view.lon += step;
    else if (e.key === 'ArrowUp') view.lat = clamp(view.lat + step, -70, 55);
    else if (e.key === 'ArrowDown') view.lat = clamp(view.lat - step, -70, 55);
    else if (e.key === 'Enter' && tie) return dive(tie);
    else return;
    idle = false;
    used();
    e.preventDefault();
  });
  tag.addEventListener('click', (e) => {
    if (!tie || e.metaKey || e.ctrlKey) return;
    e.preventDefault();
    dive(tie);
  });
  tag.addEventListener('focus', () => (idle = false));

  /* ---------- The fall: turn to the city, then drop towards its light until only light is left ---------- */
  function dive(l: Place): void {
    const page = pages[l.page];
    if (!page || flying) return;
    const href = pageUrl(`${page.id}/`);
    if (still || !globe.ok) {
      location.href = href;
      return;
    }
    flying = true;
    idle = false;
    asked = undefined;
    tie = l;
    sound.ui('turn');
    host.classList.add('is-diving');
    const link = document.createElement('link');
    link.rel = 'prefetch';
    link.href = href;
    document.head.append(link);
    const fx = w / 2;
    const fy = h * 0.46;
    const from = { lat: view.lat, lon: view.lon };
    const toLat = clamp(l.lat - elevation(fy, view), -80, 80);
    const dLon = ((((l.lon - from.lon) % 360) + 540) % 360) - 180;
    const far = Math.min(1, (Math.abs(dLon) + Math.abs(toLat - from.lat)) / 90);
    void tween(
      520 + far * 800,
      (v) => {
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, toLat, v);
      },
      ease.io,
    )
      .done.then(() => {
        host.classList.add('is-falling');
        return tween(
          1300,
          (v) => {
            const s = Math.exp(v * Math.log(36));
            view.r = home.r * s;
            view.cx = fx - (fx - home.cx) * s;
            view.cy = fy - (fy - home.cy) * s;
            globe.fall = clamp((v - 0.22) / 0.6, 0, 1);
            globe.gain = 1 + v * 0.8;
          },
          ease.in,
        ).done;
      })
      .then(() => {
        try {
          sessionStorage.setItem('och:arrive', 'dive');
          sessionStorage.setItem('och:from', `${(fx / w).toFixed(4)},${(fy / h).toFixed(4)}`);
        } catch {}
        location.href = href;
      });
  }
  addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    flying = false;
    globe.gain = 1;
    globe.fall = 0;
    host.classList.remove('is-diving', 'is-falling');
    layout();
  });

  /* ---------- "in your city": the last line of the headline is the search ---------- */
  interface Row {
    place: Place;
    /** The page this row opens: the place's own, or the nearest place that has one. */
    open?: Place;
  }
  let found: Row[] = [];
  let sel = 0;
  // Turn the globe to show a place without opening it.
  let turning: { stop(): void } | undefined;
  const turnTo = (l: Place): void => {
    if (flying || !globe.ok) return;
    idle = false;
    turning?.stop();
    const from = { lat: view.lat, lon: view.lon };
    const toLat = clamp(l.lat - elevation(focusY(), view), -70, 55);
    const dLon = ((((l.lon - from.lon) % 360) + 540) % 360) - 180 + (tall() ? 0 : 9);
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
  const choose = (i: number, turn = true): void => {
    sel = i;
    [...hits.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === sel)));
    const row = found[sel];
    input.setAttribute('aria-activedescendant', row ? `earth-hit-${sel}` : '');
    asked = row?.open;
    if (row && turn) turnTo(row.open ?? row.place);
    if (!row) return;
    const page = row.open && pages[row.open.page];
    status.textContent =
      row.open === row.place ? `${row.place.name}, ${page?.country ?? ''}. Enter opens it.` : page ? `${row.place.name} has no page yet. Enter opens the nearest city that has one, ${page.name}.` : `${row.place.name} has no page yet.`;
  };
  const paint = (): void => {
    const text = input.value.trim();
    hits.replaceChildren(
      ...found.map((row, i) => {
        const li = document.createElement('li');
        li.id = `earth-hit-${i}`;
        li.setAttribute('role', 'option');
        const name = document.createElement('b');
        name.textContent = row.place.name;
        const where = document.createElement('span');
        where.className = 'label';
        const page = row.open && pages[row.open.page];
        where.textContent = row.open === row.place ? (page?.country ?? '') : page ? `No page yet. Nearest with one: ${page.name}` : 'No page yet';
        const go = document.createElement('i');
        go.className = 'go';
        li.append(name, where, go);
        li.addEventListener('click', () => row.open && dive(row.open));
        li.addEventListener('pointerenter', (e) => e.pointerType === 'mouse' && i !== sel && choose(i));
        return li;
      }),
    );
    if (text && !found.length) {
      const li = document.createElement('li');
      li.className = 'none label';
      li.textContent = 'No light by that name. Cities, at the top, lists every page.';
      hits.append(li);
      status.textContent = li.textContent;
    }
    if (!text) status.textContent = '';
    input.setAttribute('aria-expanded', String(found.length > 0));
    host.classList.toggle('is-finding', Boolean(text));
    choose(0);
  };
  input.addEventListener('input', () => {
    used();
    found = match(input.value, lights, tall() ? 3 : 4).map((place) => ({ place, open: place.page >= 0 ? place : nearestPage(place, lights) }));
    paint();
  });
  input.addEventListener('focus', () => {
    idle = false;
    pointer.in = false;
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!found.length) return;
      e.preventDefault();
      // The list is drawn upwards from the field, so the up arrow moves away from it.
      choose((sel + (e.key === 'ArrowUp' ? 1 : -1) + found.length) % found.length);
    } else if (e.key === 'Escape' && input.value) {
      input.value = '';
      found = [];
      paint();
    }
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const open = found[sel]?.open;
    if (open) dive(open);
  });

  if (globe.ok) onFrame(frame);
}
