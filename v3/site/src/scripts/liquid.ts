// The liquid in the reveal. A head chases the pointer on a soft spring, so it
// lags and overshoots a little; it leaves drops along its path that swell, hold,
// sag and drain away. The drops are summed as a field (metaballs) and the edge
// is where the field crosses one, found by marching squares on a coarse grid.
// That gives an edge that necks, merges and pulls apart like something viscous,
// rather than a row of circles. Output is SVG path data for CSS clip-path.

interface Drop {
  x: number;
  y: number;
  r: number;
  vy: number;
  born: number;
}

export interface LiquidFrame {
  /** The wet area: cells inside the edge, as path data. Empty when dry. */
  fill: string;
  /** The edge itself, as line segments, for the rim. */
  edge: string;
}

const GROW = 320;
const HOLD = 700;
const LIFE = 2300;
/** How fast a drop starts to sag once it has held, in px/s². */
const SAG = 46;

const easeOut = (t: number) => 1 - (1 - t) ** 3;
const easeInOut = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

export class Liquid {
  private drops: Drop[] = [];
  private head = { x: 0, y: 0, vx: 0, vy: 0, live: false };
  private target = { x: 0, y: 0, on: false };
  private lastDrop = { x: NaN, y: NaN };
  private w = 0;
  private h = 0;
  /** Grid cell in px. Smaller is smoother and slower. */
  private cell: number;
  private field = new Float32Array(0);
  private cols = 0;
  private rows = 0;
  flood = 0;
  private floodAt = { x: 0, y: 0 };

  constructor(cell = 6) {
    this.cell = cell;
  }

  resize(w: number, h: number) {
    this.w = w;
    this.h = h;
    this.cols = Math.ceil(w / this.cell) + 1;
    this.rows = Math.ceil(h / this.cell) + 1;
    this.field = new Float32Array(this.cols * this.rows);
  }

  /** Where the pointer is, or null when it has left. */
  point(x: number | null, y = 0) {
    if (x === null) {
      this.target.on = false;
      return;
    }
    if (!this.target.on && !this.head.live) {
      this.head = { x, y, vx: 0, vy: 0, live: true };
      this.lastDrop = { x: NaN, y: NaN };
    }
    this.target = { x, y, on: true };
  }

  /** A tap: one large drop where it landed. */
  splash(x: number, y: number, now: number) {
    this.drops.push({ x, y, r: this.size() * 1.5, vy: 0, born: now });
  }

  /** Fill the whole box from one point (the button), or drain it. */
  floodFrom(x: number, y: number) {
    this.floodAt = { x, y };
  }

  get busy(): boolean {
    return this.drops.length > 0 || this.head.live || this.flood > 0;
  }

  private size() {
    return Math.max(34, Math.min(84, this.w * 0.085));
  }

  step(dt: number, now: number) {
    const hd = this.head;
    if (hd.live) {
      // A soft spring, a little under critical damping: the head lags and settles.
      const k = 70;
      const c = 2 * Math.sqrt(k) * 0.78;
      const tx = this.target.on ? this.target.x : hd.x;
      const ty = this.target.on ? this.target.y : hd.y;
      hd.vx += (k * (tx - hd.x) - c * hd.vx) * dt;
      hd.vy += (k * (ty - hd.y) - c * hd.vy) * dt;
      hd.x += hd.vx * dt;
      hd.y += hd.vy * dt;
      const speed = Math.hypot(hd.vx, hd.vy);
      const R = this.size();
      // Fast strokes leave thinner trails; a slow hand leaves a pool.
      const r = R * (1.12 - Math.min(0.5, speed / 2600));
      const gap = Number.isNaN(this.lastDrop.x) ? Infinity : Math.hypot(hd.x - this.lastDrop.x, hd.y - this.lastDrop.y);
      if (gap > r * 0.32) {
        this.drops.push({ x: hd.x, y: hd.y, r, vy: 0, born: now });
        this.lastDrop = { x: hd.x, y: hd.y };
      }
      if (!this.target.on && speed < 4) hd.live = false;
    }
    for (let i = this.drops.length - 1; i >= 0; i--) {
      const d = this.drops[i];
      const age = now - d.born;
      if (age > LIFE) {
        this.drops.splice(i, 1);
        continue;
      }
      if (age > HOLD) {
        d.vy += SAG * dt;
        d.y += d.vy * dt;
      }
    }
    // Keep the field cheap: the oldest drops go first.
    if (this.drops.length > 140) this.drops.splice(0, this.drops.length - 140);
  }

  private radius(d: Drop, now: number): number {
    const age = now - d.born;
    if (age < GROW) return d.r * easeOut(age / GROW);
    if (age < HOLD) return d.r;
    return d.r * (1 - easeInOut((age - HOLD) / (LIFE - HOLD)));
  }

  frame(now: number): LiquidFrame {
    const { cols, rows, cell, field } = this;
    field.fill(0);
    const add = (x: number, y: number, r: number) => {
      if (r < 0.5) return;
      const r2 = r * r;
      // Beyond four radii a drop adds under a sixteenth: leave it out.
      const reach = r * 4;
      const c0 = Math.max(0, Math.floor((x - reach) / cell));
      const c1 = Math.min(cols - 1, Math.ceil((x + reach) / cell));
      const j0 = Math.max(0, Math.floor((y - reach) / cell));
      const j1 = Math.min(rows - 1, Math.ceil((y + reach) / cell));
      for (let j = j0; j <= j1; j++) {
        const dy = j * cell - y;
        const row = j * cols;
        for (let i = c0; i <= c1; i++) {
          const dx = i * cell - x;
          field[row + i] += r2 / (dx * dx + dy * dy + 1);
        }
      }
    };
    for (const d of this.drops) add(d.x, d.y, this.radius(d, now) * 0.62);
    if (this.flood > 0) add(this.floodAt.x, this.floodAt.y, this.flood * Math.hypot(this.w, this.h) * 0.9);

    let fill = '';
    let edge = '';
    const v = (i: number, j: number) => field[j * cols + i];
    const f1 = (n: number) => n.toFixed(1);
    for (let j = 0; j < rows - 1; j++) {
      let run = -1;
      const y0 = j * cell;
      const y1 = y0 + cell;
      for (let i = 0; i < cols - 1; i++) {
        const a = v(i, j);
        const b = v(i + 1, j);
        const c = v(i + 1, j + 1);
        const d = v(i, j + 1);
        const inA = a >= 1;
        const inB = b >= 1;
        const inC = c >= 1;
        const inD = d >= 1;
        const full = inA && inB && inC && inD;
        if (full) {
          if (run < 0) run = i;
          continue;
        }
        if (run >= 0) {
          fill += `M${run * cell} ${y0}H${i * cell}V${y1}H${run * cell}Z`;
          run = -1;
        }
        if (!(inA || inB || inC || inD)) continue;
        // Walk the cell's corners clockwise; where the inside changes, add the crossing.
        const x0 = i * cell;
        const x1 = x0 + cell;
        const corners: [number, number, number, boolean][] = [
          [x0, y0, a, inA],
          [x1, y0, b, inB],
          [x1, y1, c, inC],
          [x0, y1, d, inD],
        ];
        const poly: string[] = [];
        const cross: string[] = [];
        for (let k = 0; k < 4; k++) {
          const [px, py, pv, pin] = corners[k];
          const [qx, qy, qv, qin] = corners[(k + 1) % 4];
          if (pin) poly.push(`${f1(px)} ${f1(py)}`);
          if (pin !== qin) {
            const t = (1 - pv) / (qv - pv);
            const pt = `${f1(px + (qx - px) * t)} ${f1(py + (qy - py) * t)}`;
            poly.push(pt);
            cross.push(pt);
          }
        }
        fill += `M${poly.join('L')}Z`;
        for (let k = 0; k + 1 < cross.length; k += 2) edge += `M${cross[k]}L${cross[k + 1]}`;
      }
      if (run >= 0) fill += `M${run * cell} ${y0}H${(cols - 1) * cell}V${y1}H${run * cell}Z`;
    }
    return { fill, edge };
  }

  clear() {
    this.drops = [];
    this.head.live = false;
    this.target.on = false;
    this.flood = 0;
  }
}
