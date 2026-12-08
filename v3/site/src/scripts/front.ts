// The front door: the night globe, the three lines that run from the headline to a city,
// the drop of liquid under the pointer, finding a city by name, and the fall into a city's
// light. One thing moves by itself, once: the lights coming on. Everything after that moves
// because the visitor moved it (DESIGN.md section 20).
import { sound } from './audio';
import { Spring, afterPaint, base, clamp, ease, finePointer, lerp, onFrame, pageUrl, reduced, tween } from './core';
import { NEAR, loadPlaces, match, nearestPage, type PageRef, type Place } from './find';
import { GLOW, LIGHT } from './arrive-light';
import { DIST, Globe, aim, cast, cross, geo, homeCamera, place, project, projectPoint, unit, type Camera, type Vec3, type View } from './globe';

/** A dense part of the Earth to open on: the visitor's own where the device's time zone names it,
    otherwise Europe to Asia. The time zone is read on the device and goes nowhere. */
function region(): { lat: number; lon: number } {
  let zone = '';
  let east = 0;
  try {
    zone = Intl.DateTimeFormat().resolvedOptions().timeZone ?? '';
    const year = new Date().getFullYear();
    // Hours east of Greenwich in standard time.
    east = -Math.max(new Date(year, 0, 1).getTimezoneOffset(), new Date(year, 6, 1).getTimezoneOffset()) / 60;
  } catch {}
  const lon = east * 15;
  const area = zone.split('/')[0];
  if (area === 'America') {
    const south = /Sao_Paulo|Argentina|Buenos_Aires|Santiago|Montevideo|Asuncion|La_Paz|Lima|Bogota|Guayaquil|Caracas|Bahia|Fortaleza|Recife|Belem|Manaus|Cuiaba|Campo_Grande|Araguaina|Maceio|Santarem|Porto_Velho|Boa_Vista|Rio_Branco|Noronha|Cordoba|Punta_Arenas|Cayenne|Paramaribo|Guyana/;
    return south.test(zone) ? { lat: -22, lon: clamp(lon, -62, -46) } : { lat: 38, lon: clamp(lon, -106, -80) };
  }
  if (area === 'Europe' || area === 'Atlantic' || area === 'Arctic') return { lat: 48, lon: clamp(lon, 2, 24) };
  if (area === 'Africa') return { lat: 14, lon: clamp(lon, 4, 32) };
  if (area === 'Asia') {
    const at = clamp(lon, 48, 126);
    return { lat: at < 62 ? 30 : at < 97 ? 22 : 33, lon: at };
  }
  if (area === 'Indian') return { lat: 18, lon: 76 };
  if (area === 'Australia') return { lat: -30, lon: clamp(lon, 134, 150) };
  if (area === 'Pacific' && east >= 10) return { lat: -34, lon: 156 };
  return { lat: 28, lon: 96 };
}

const el = document.querySelector<HTMLElement>('[data-earth]');
const canvas = el?.querySelector<HTMLCanvasElement>('[data-earth-canvas]');
// The globe starts once the page has been painted, so the first view never waits for it.
const begin = (): void => {
  if (!el || !canvas) return;
  const host: HTMLElement = el;
  const globe = new Globe(canvas);
  const still = reduced();
  const q = <T extends Element>(s: string): T => host.querySelector<T>(s)!;
  const VOICES = ['official', 'news', 'search'];
  const globeEl = q<HTMLElement>('[data-earth-globe]');
  const tag = q<HTMLAnchorElement>('[data-earth-tag]');
  const tagName = q<HTMLElement>('[data-earth-tag-name]');
  const tagWhere = q<HTMLElement>('[data-earth-tag-where]');
  const note = q<HTMLElement>('[data-earth-note]');
  const form = q<HTMLFormElement>('[data-earth-find]');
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
  const open = region();
  const view: View = { lat: open.lat - 28, lon: open.lon };
  let home: Camera = homeCamera(0, 0, 1);
  let cam: Camera = home;
  /** How fast a turning Earth comes to rest once it is let go. */
  const GLIDE = 2.1;
  let velLon = 0;
  let velLat = 0;
  let dragging = false;
  let flying = false;
  let visible = true;
  let touched = false;
  // Set once the place list is in. Until then no frame is asked for.
  let armed = false;
  let hover: Place | undefined;
  /** The city the three lines run to, and one the visitor asked for by name. */
  let tie: Place | undefined;
  let asked: Place | undefined;
  let anchors: { x: number; y: number }[] = [];
  let words = { right: 0, top: 0 };
  let tiesOk = false;
  const pointer = { x: -999, y: -999, in: false };
  // The drop: four bodies on a chain. The first keeps to the pointer; each of the others
  // follows the one before it a little late, so the drop draws out behind a fast pointer and
  // closes up into a round when the pointer rests. Their squares sum to one.
  const SHARE = [0.72, 0.5, 0.38, 0.3];
  const chain = [
    { x: new Spring(0, 0, 900, 52), y: new Spring(0, 0, 900, 52) },
    { x: new Spring(0, 0, 120, 12), y: new Spring(0, 0, 120, 12) },
    { x: new Spring(0, 0, 90, 10.5), y: new Spring(0, 0, 90, 10.5) },
    { x: new Spring(0, 0, 64, 9), y: new Spring(0, 0, 64, 9) },
  ];
  const lr = new Spring(0, 0, 150, 19);
  const ex = new Spring(0, 0, 60, 13);
  const ey = new Spring(0, 0, 60, 13);

  // A machine that cannot hold the frame rate gets a smaller picture, never a slower one.
  let quality = 1;
  let slow = 0;
  const pixels = (): number => Math.min(devicePixelRatio || 1, w * h > 1.6e6 ? 1.5 : 2) * quality;
  const tall = (): boolean => w < 740 || w < h * 0.8;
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
  // A place the lines may run to: on the near side, clear of the words and the edges.
  // On a wide window it is also to the right of the headline's line ends, so no line doubles back over the words.
  const usable = (p: { x: number; y: number; front: boolean }, slack = 0): boolean =>
    p.front &&
    p.x > (tall() ? w * 0.07 : Math.max(...anchors.map((a) => a.x), w * 0.3) + 24) - slack &&
    p.x < w * (tall() ? 0.72 : 0.86) + slack &&
    p.y > 104 - slack &&
    p.y < (p.x < words.right + 30 ? words.top - 46 : h * 0.8) + slack;
  // The middle of the lit picture: where the opening region is centred, and where a city asked for is brought.
  const focusY = (): number => h * (tall() ? 0.3 : 0.42);
  const focusX = (): number => w * (tall() ? 0.5 : 0.6);
  const layout = (): void => {
    w = host.clientWidth;
    h = host.clientHeight;
    // The sphere is larger than the window, so its lit side fills it and the limb arcs across the top.
    // A phone is framed by itself: a smaller sphere, seen more nearly face on, so the lights sit above the words.
    const r = tall() ? Math.max(h * 0.62, w * 0.95) : Math.max(w * 0.85, h * 1.25);
    home = homeCamera(w / 2, h * 0.07 + r, r);
    if (!flying) cam = home;
    globe.resize(w, h, pixels(), home.f);
    globe.scale = tall() ? 0.8 : 1;
    measure();
    if (!touched) frameOn();
  };
  // The opening view: the region is centred on the middle of the lit picture. If no city with a
  // page falls where the lines can reach it, the nearest one to the region is brought there instead.
  const frameOn = (): void => {
    const at = cast(focusX(), focusY(), home);
    if (!at) return;
    Object.assign(view, aim(open.lat, open.lon, at));
    const paged = lights.filter((l) => l.page >= 0);
    if (!paged.length || !anchors.length || paged.some((l) => usable(project(l.lat, l.lon, view, home)))) return;
    const near = nearestPage({ name: '', lat: open.lat, lon: open.lon, size: 0, page: -1 }, lights);
    if (near) Object.assign(view, aim(near.lat, near.lon, at));
    view.lat = clamp(view.lat, -80, 52);
  };

  host.classList.add('is-open');
  globe.focus = geo(open.lat, open.lon);
  if (!globe.ok) {
    // No WebGL: the still stays, and the search and the city index open every city.
    host.classList.add('is-still');
  } else {
    layout();
    new ResizeObserver(() => {
      layout();
      wake();
    }).observe(host);
    new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) wake();
    }).observe(host);
  }
  void document.fonts.ready.then(() => {
    measure();
    tiesOk = true;
    if (!touched && globe.ok) frameOn();
    wake();
  });
  // The place list comes first. The search is the way in for anyone who never touches the globe,
  // so it does not wait behind the Earth's picture or behind the first frame, which are the two
  // heavy things here: nothing is drawn, and the picture is not put up, until the list is in
  // (or has failed). The canvas is hidden until the lights come on, so nothing is lost by it.
  const data = loadPlaces()
    .then((f) => {
      pages = f.pages;
      lights = f.places;
      globe.setLights(lights);
      if (!touched && globe.ok) frameOn();
    })
    .catch(() => undefined);
  void data.then(() => {
    armed = true;
    wake();
    // A name typed before the places arrived is looked up now.
    if (lights.length && input.value.trim()) find();
  });
  const image = (async (): Promise<void> => {
    if (!globe.ok) return;
    const big = globe.maxTexture >= 4096 && Math.max(innerWidth, innerHeight) * (devicePixelRatio || 1) > 1100;
    const url = `${base()}globe/night-${big ? 4096 : 2048}.webp`;
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error('no image');
      const picture = await createImageBitmap(await res.blob());
      await data;
      globe.setImage(picture);
    } catch {
      await new Promise<void>((resolve) => {
        const img = new Image();
        img.decoding = 'async';
        img.onload = () =>
          void data.then(() => {
            globe.setImage(img);
            resolve();
          });
        img.onerror = () => resolve();
        img.src = url;
      });
    }
  })();
  // The one thing that moves by itself: the lights come on, region by region, in a second and a half.
  void Promise.all([image, data]).then(() => {
    if (!globe.ok) return;
    host.classList.add('is-live');
    wake();
    void tween(
      1500,
      (v) => {
        globe.on = v;
        globe.body = clamp(v / 0.3, 0, 1);
        // The three lines and the city's label arrive with the lights, as part of the same moment.
        host.style.setProperty('--lit', clamp((v - 0.35) / 0.65, 0, 1).toFixed(3));
      },
      (t) => t,
    );
  });

  /* ---------- The frame ---------- */
  // The loop runs only while something is changing. At rest it stops, and the page asks the
  // browser for nothing until the visitor moves, types, or the window changes.
  let stop: (() => void) | undefined;
  let quiet = 0;
  const sleep = (): void => {
    stop?.();
    stop = undefined;
  };
  const wake = (): void => {
    quiet = 0;
    if (armed && !stop && globe.ok) stop = onFrame(frame);
  };
  let drawn = '';
  const frame = (dt: number): void => {
    if (!globe.ok) return;
    if (!visible) return sleep();
    if (!dragging && !flying && (velLon || velLat)) {
      view.lon += velLon * dt;
      view.lat = clamp(view.lat + velLat * dt, -80, 52);
      const drag = Math.exp(-GLIDE * dt);
      velLon *= drag;
      velLat *= drag;
      if (Math.abs(velLon) + Math.abs(velLat) < 0.02) velLon = velLat = 0;
    }

    // The drop trails the pointer, on pointer devices only, and never while the Earth is being turned.
    const R = clamp(Math.min(w, h) * 0.125, 72, 122);
    const on = pointer.in && !flying && !dragging && finePointer() && globe.liquid;
    chain.forEach((c, i) => {
      const lead = i ? chain[i - 1] : undefined;
      c.x.target = lead ? lead.x.x : pointer.x;
      c.y.target = lead ? lead.y.x : pointer.y;
      c.x.step(dt);
      c.y.step(dt);
      if (lead) {
        // It stretches, but it does not break.
        const far = Math.hypot(c.x.x - lead.x.x, c.y.x - lead.y.x);
        const most = (SHARE[i - 1] + SHARE[i]) * R * 0.86;
        if (far > most) {
          c.x.x = lead.x.x + ((c.x.x - lead.x.x) * most) / far;
          c.y.x = lead.y.x + ((c.y.x - lead.y.x) * most) / far;
        }
      }
    });
    lr.target = on ? 1 : 0;
    lr.step(dt);
    const grown = clamp(lr.x, 0, 1.15);
    const hx = chain[0].x.x;
    const hy = chain[0].y.x;
    globe.lift = clamp(grown, 0, 1);
    globe.drops = chain.map((c, i) => ({ x: c.x.x, y: c.y.x, r: SHARE[i] * R * grown }));
    // Over the city's label the choice holds, so the label can be reached and pressed.
    hover = onTag ? tie : undefined;
    if (on && !onTag) {
      let best = R * 0.62;
      for (const l of lights) {
        const p = project(l.lat, l.lon, view, cam);
        if (!p.front) continue;
        const d = Math.hypot(p.x - hx, p.y - hy) - (l.page >= 0 ? 16 : 0);
        if (d < best) {
          best = d;
          hover = l;
        }
      }
    }
    const bare = Boolean(hover && hover.page < 0);
    note.classList.toggle('is-on', bare);
    if (hover && bare) {
      if (note.dataset.for !== hover.name) {
        note.dataset.for = hover.name;
        note.textContent = `${hover.name}. No page yet`;
      }
      note.style.transform = `translate3d(${(hx + R + 18).toFixed(1)}px,${(hy - 9).toFixed(1)}px,0)`;
    }

    // Which city the three lines run to: the one under the drop, the one asked for by name,
    // or else the lit page nearest the middle of the picture, kept until it turns out of reach.
    let next = tie;
    if (!flying) {
      const pick = asked ?? (hover && hover.page >= 0 ? hover : undefined);
      if (pick && usable(project(pick.lat, pick.lon, view, cam), 40)) next = pick;
      else if (!next || !usable(project(next.lat, next.lon, view, cam), 24)) {
        next = undefined;
        let best = Infinity;
        for (const l of lights) {
          if (l.page < 0) continue;
          const p = project(l.lat, l.lon, view, cam);
          if (!usable(p)) continue;
          const d = Math.hypot(p.x - focusX(), (p.y - focusY()) * 1.4);
          if (d < best) {
            best = d;
            next = l;
          }
        }
      }
    }
    const first = !tie;
    if (next !== tie) {
      tie = next;
      const page = tie && pages[tie.page];
      tag.hidden = !page;
      if (tie && page) {
        tagName.textContent = tie.name;
        tagWhere.textContent = page.country ? `${page.country} · ` : '';
        tag.href = pageUrl(`${page.id}/`);
        if (!first) sound.ui('take');
      }
    }
    const end = tie && !flying ? project(tie.lat, tie.lon, view, cam) : undefined;
    if (end) {
      ex.target = end.x;
      ey.target = end.y;
      // The first city is simply there. After that the lines swing from one city to the next.
      if (first || dragging || velLon || velLat) {
        ex.x = end.x;
        ey.x = end.y;
        ex.v = ey.v = 0;
      }
      ex.step(dt);
      ey.step(dt);
    }
    const shown = Boolean(end && tiesOk);
    ties.forEach((path, i) => {
      const a = anchors[i];
      if (!a || !shown) return path.setAttribute('d', '');
      const tx = ex.x;
      const ty = ey.x + 13;
      const out = Math.max(70, Math.abs(tx - a.x) * 0.5);
      const up = Math.max(46, (a.y - ty) * 0.55);
      path.setAttribute('d', `M${a.x.toFixed(1)} ${a.y.toFixed(1)}C${(a.x + out).toFixed(1)} ${a.y.toFixed(1)} ${tx.toFixed(1)} ${(ty + up).toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}`);
    });
    tag.classList.toggle('is-on', shown);
    if (end) {
      // The label sits to the right of its light, or to the left where there is no room, and never leaves the window.
      const off = 22;
      const wide = tag.offsetWidth;
      const left = ex.x + off + wide > w - 12;
      const x = clamp(left ? ex.x - off - wide : ex.x + off, 8, Math.max(8, w - wide - 8));
      tag.style.transform = `translate3d(${x.toFixed(1)}px,${(ey.x - tag.offsetHeight * 0.42).toFixed(1)}px,0)`;
    }

    // Draw only when the picture has changed, so a page at rest costs nothing.
    const now = [view.lat, view.lon, cam.f, cam.px, cam.py, cam.eye[0], cam.eye[1], cam.eye[2], globe.on, globe.fall, globe.bloom.v, globe.lift, globe.out, hx, hy, chain[3].x.x, chain[3].y.x, w, h, quality]
      .map((n) => n.toFixed(3))
      .join();
    if (now === drawn) {
      // The picture has held still for most of a second and nothing is in hand. Counted in
      // time, not frames, so a slow machine goes to rest as soon as a fast one.
      quiet += dt;
      if (quiet > 0.75 && !dragging && !flying && (!end || (ex.resting && ey.resting))) sleep();
      return;
    }
    quiet = 0;
    drawn = now;
    slow = dt > 0.034 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow > 20 && quality > 0.45) {
      quality = Math.max(0.45, quality * 0.78);
      slow = 0;
      globe.resize(w, h, pixels(), home.f);
    }
    globe.draw(view, cam);
  };

  /* ---------- Turning it: the Earth follows the hand, and keeps turning a little when let go ---------- */
  let last = { x: 0, y: 0, t: 0 };
  let moved = 0;
  const used = (): void => {
    touched = true;
    host.classList.add('is-used');
  };
  // How far the ground under the hand moves for one pixel, near the middle of the picture.
  const degPerPx = (): number => 130 / home.f;
  canvas.addEventListener('pointerdown', (e) => {
    if (flying) return;
    dragging = true;
    moved = 0;
    velLon = velLat = 0;
    last = { x: e.clientX, y: e.clientY, t: performance.now() };
    canvas.setPointerCapture(e.pointerId);
    host.classList.add('is-dragging');
  });
  let onTag = false;
  host.addEventListener('pointermove', (e) => {
    const r = host.getBoundingClientRect();
    pointer.x = e.clientX - r.left;
    pointer.y = e.clientY - r.top;
    const over = e.target as Element;
    // The drop keeps to the picture: it closes over the search field and its matches.
    const inside = e.pointerType === 'mouse' && !over.closest?.('.earth__in, .earth__hits');
    onTag = Boolean(over.closest?.('[data-earth-tag]'));
    if (inside && !pointer.in) {
      // The drop opens where the pointer comes in, all of it in one place.
      chain.forEach((c) => {
        c.x.x = pointer.x;
        c.y.x = pointer.y;
        c.x.v = c.y.v = 0;
      });
    }
    pointer.in = inside;
    if (!dragging) return;
    const now = performance.now();
    const dx = e.clientX - last.x;
    const dy = e.clientY - last.y;
    const dt = Math.max(8, now - last.t) / 1000;
    moved += Math.abs(dx) + Math.abs(dy);
    if (moved > 8) used();
    const k = degPerPx();
    view.lon -= dx * k;
    view.lat = clamp(view.lat + dy * k, -80, 52);
    velLon = lerp(velLon, (-dx * k) / dt, 0.5);
    velLat = lerp(velLat, (dy * k) / dt, 0.5);
    last = { x: e.clientX, y: e.clientY, t: now };
  });
  const release = (e: PointerEvent): void => {
    if (!dragging) return;
    dragging = false;
    host.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    if (performance.now() - last.t > 120 || moved <= 8 || still) velLon = velLat = 0;
    if (moved > 8) return;
    // A press without a drag chooses: the light under the drop, or the nearest ringed light under a finger.
    const r = host.getBoundingClientRect();
    const px = e.clientX - r.left;
    const py = e.clientY - r.top;
    let pick = hover && hover.page >= 0 ? hover : undefined;
    if (!pick) {
      let best = e.pointerType === 'mouse' ? 26 : 44;
      for (const l of lights) {
        if (l.page < 0) continue;
        const p = project(l.lat, l.lon, view, cam);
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
  host.addEventListener('pointerleave', () => (pointer.in = false));
  // The arrow keys give the Earth a push, and it comes to rest a step further round, as it does after a drag.
  globeEl.addEventListener('keydown', (e) => {
    if (e.target !== globeEl || flying) return;
    const step = e.shiftKey ? 24 : 8;
    const push = (lon: number, lat: number): void => {
      if (still) {
        view.lon += lon;
        view.lat = clamp(view.lat + lat, -80, 52);
      } else {
        velLon += lon * GLIDE;
        velLat += lat * GLIDE;
      }
    };
    if (e.key === 'ArrowLeft') push(-step, 0);
    else if (e.key === 'ArrowRight') push(step, 0);
    else if (e.key === 'ArrowUp') push(0, step);
    else if (e.key === 'ArrowDown') push(0, -step);
    else if (e.key === 'Enter' && tie) {
      e.preventDefault();
      return dive(tie);
    } else return;
    used();
    e.preventDefault();
  });
  tag.addEventListener('click', (e) => {
    if (!tie || e.metaKey || e.ctrlKey) return;
    e.preventDefault();
    dive(tie);
  });

  /* ---------- The fall. The Earth turns the city to the middle of the picture, then the camera
     leaves its place and flies down to it: the limb climbs out of the window, nearer lights pass
     wider and faster than far ones, and the city's own light opens until it is all there is. ---------- */
  function dive(l: Place): void {
    const page = pages[l.page];
    if (!page || flying) return;
    const href = pageUrl(`${page.id}/`);
    if (still || !globe.ok) {
      location.href = href;
      return;
    }
    flying = true;
    wake();
    asked = undefined;
    tie = l;
    velLon = velLat = 0;
    sound.ui('turn');
    host.classList.add('is-diving');
    // Any key or press during the fall goes straight to the page.
    let gone = false;
    const skip = (): void => {
      if (gone) return;
      gone = true;
      location.href = href;
    };
    window.setTimeout(() => {
      addEventListener('keydown', skip, { once: true });
      addEventListener('pointerdown', skip, { once: true });
    }, 120);
    const link = document.createElement('link');
    link.rel = 'prefetch';
    link.href = href;
    document.head.append(link);
    const fx = w / 2;
    const fy = h * 0.46;
    const from = { lat: view.lat, lon: view.lon };
    const seat = cast(fx, fy, home) ?? ([0, 0, 1] as Vec3);
    const to = aim(l.lat, l.lon, seat);
    to.lat = clamp(to.lat, -85, 85);
    const dLon = ((((to.lon - from.lon) % 360) + 540) % 360) - 180;
    const far = Math.min(1, (Math.abs(dLon) + Math.abs(to.lat - from.lat)) / 90);
    void tween(
      300 + far * 450,
      (v) => {
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, to.lat, v);
      },
      ease.io,
    )
      .done.then(() => {
        host.classList.add('is-falling');
        const city = place(l.lat, l.lon, view);
        const start: Vec3 = [0, 0, DIST];
        // It stops just above the ground, over the city.
        const low: Vec3 = [city[0] * 1.012, city[1] * 1.012, city[2] * 1.012];
        const wide = 0.78 * Math.max(w, h);
        // The glow is measured from the city to the window's farthest corner, as the page it lands on measures it.
        const reach = Math.hypot(Math.max(fx, w - fx), Math.max(fy, h - fy));
        const rate = 4.4;
        return tween(
          1300,
          (v) => {
            // The way left to go shrinks by the same share every moment, which is what falling looks like.
            const s = (Math.exp(-rate * Math.pow(v, 1.5)) - Math.exp(-rate)) / (1 - Math.exp(-rate));
            const eye: Vec3 = [low[0] + (start[0] - low[0]) * s, low[1] + (start[1] - low[1]) * s, low[2] + (start[2] - low[2]) * s];
            // The camera comes round to face the city as it nears it, and its view widens.
            const face = clamp(v / 0.55, 0, 1);
            const turn = face * face * (3 - 2 * face);
            const ahead = unit([city[0] - eye[0], city[1] - eye[1], city[2] - eye[2]]);
            const fwd = unit([ahead[0] * turn, ahead[1] * turn, -1 + (ahead[2] + 1) * turn]);
            const right = unit(cross(fwd, [0, 1, 0]));
            const up = cross(right, fwd);
            const height = Math.hypot(eye[0], eye[1], eye[2]);
            const f = Math.max(home.f * Math.pow(Math.sqrt(Math.max(height * height - 1, 1e-5)) / Math.sqrt(DIST * DIST - 1), 0.6), Math.min(wide, home.f));
            // Whatever the camera does, the city keeps its place in the window.
            const at = projectPoint(city, { eye, right, up, fwd, f, px: 0, py: 0 });
            cam = { eye, right, up, fwd, f, px: fx - at.x, py: fy - at.y };
            globe.fall = clamp((v - 0.3) / 0.45, 0, 1);
            globe.gain = 1 + v * 0.9;
            // The last third: the city's light opens, and at the very end it is the whole picture.
            const open = clamp((v - 0.68) / 0.32, 0, 1);
            globe.bloom = { x: fx, y: fy, v: open * open * GLOW.a, r: lerp(40, reach * GLOW.r, open * open) };
            globe.light = reach * LIGHT.r;
            globe.out = clamp((v - 0.86) / 0.14, 0, 1);
          },
          (t) => t,
        ).done;
      })
      .then(() => {
        if (gone) return;
        gone = true;
        try {
          sessionStorage.setItem('och:arrive', 'dive');
          sessionStorage.setItem('och:from', `${(fx / w).toFixed(4)},${(fy / h).toFixed(4)}`);
        } catch {}
        location.href = href;
      });
  }
  // The fall is its own way into the next page, so the shell's page turn stands aside for it.
  addEventListener('pageswap', (e) => {
    if (flying) (e as Event & { viewTransition?: { skipTransition(): void } }).viewTransition?.skipTransition();
  });
  addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    flying = false;
    globe.gain = 1;
    globe.fall = 0;
    globe.bloom.v = 0;
    globe.out = 0;
    host.classList.remove('is-diving', 'is-falling');
    layout();
    wake();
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
    touched = true;
    wake();
    turning?.stop();
    velLon = velLat = 0;
    const from = { lat: view.lat, lon: view.lon };
    const seat = cast(focusX(), focusY(), home) ?? ([0, 0, 1] as Vec3);
    const to = aim(l.lat, l.lon, seat);
    to.lat = clamp(to.lat, -80, 52);
    const dLon = ((((to.lon - from.lon) % 360) + 540) % 360) - 180;
    turning = tween(
      900,
      (v) => {
        if (flying || dragging) return;
        view.lon = from.lon + dLon * v;
        view.lat = lerp(from.lat, to.lat, v);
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
        where.textContent = row.open === row.place ? (page?.country ?? '') : page ? `No page yet. Nearest with one: ${page.name}` : 'No page yet, and none nearby';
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
  function find(): void {
    used();
    found = match(input.value, lights, tall() ? 3 : 4).map((place) => ({ place, open: place.page >= 0 ? place : nearestPage(place, lights, NEAR) }));
    paint();
  }
  input.addEventListener('input', find);
  input.addEventListener('focus', () => (pointer.in = false));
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

  // Anything the visitor does wakes the loop. Every change the frame draws starts from one of these.
  for (const kind of ['pointermove', 'pointerdown', 'pointerup', 'pointercancel', 'keydown', 'keyup', 'wheel', 'touchstart', 'focusin', 'focusout', 'input', 'click'])
    addEventListener(kind, wake, { capture: true, passive: true });
  addEventListener('resize', wake);
  wake();
};
void afterPaint().then(begin);
