// Optional sound. Off until asked for. Each voice has an articulation that matches
// how it is drawn: the official line is held (solid), news is struck (dashed),
// search is tapped (dotted). Pitch follows a line's height on the staff.
// Nothing here is a sample: every tone is made in the browser.

type VoiceId = 'official' | 'news' | 'search';
const KEY = 'och:sound';
// D dorian without its sixth and third: open, never sour when voices cross.
const SCALE = [0, 2, 5, 7, 9];
const ROOT = { official: 146.83, news: 293.66, search: 587.33 } as const;

/** A height on the staff (standard deviations from the middle line) as a pitch. */
function pitch(voice: VoiceId, z: number): number {
  const step = Math.round(((Math.max(-3.3, Math.min(3.3, z)) + 3.3) / 6.6) * 9);
  const oct = Math.floor(step / SCALE.length);
  return ROOT[voice] * Math.pow(2, oct + SCALE[step % SCALE.length] / 12 - 0.5);
}

class Sound {
  on = false;
  private ctx?: AudioContext;
  private out?: GainNode;
  private wet?: GainNode;
  private held?: { osc: OscillatorNode; osc2: OscillatorNode; gain: GainNode; until: number };
  private last: Record<string, number> = {};
  private listeners = new Set<(on: boolean) => void>();

  /** True when the visitor asked for sound earlier in this visit. A gesture is still needed to start it. */
  get wanted(): boolean {
    try {
      return sessionStorage.getItem(KEY) === '1';
    } catch {
      return false;
    }
  }
  onChange(fn: (on: boolean) => void): void {
    this.listeners.add(fn);
  }

  async enable(): Promise<void> {
    if (!this.ctx) {
      const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      this.ctx = ctx;
      this.out = ctx.createGain();
      this.out.gain.value = 0;
      const comp = ctx.createDynamicsCompressor();
      comp.threshold.value = -18;
      this.out.connect(comp).connect(ctx.destination);
      // A short room, made from decaying noise.
      const len = Math.floor(ctx.sampleRate * 2.2);
      const impulse = ctx.createBuffer(2, len, ctx.sampleRate);
      for (let c = 0; c < 2; c++) {
        const ch = impulse.getChannelData(c);
        for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.6);
      }
      const verb = ctx.createConvolver();
      verb.buffer = impulse;
      this.wet = ctx.createGain();
      this.wet.gain.value = 0.32;
      this.wet.connect(verb).connect(this.out);
    }
    try {
      await this.ctx.resume();
    } catch {
      return;
    }
    this.on = true;
    this.out!.gain.setTargetAtTime(0.7, this.ctx.currentTime, 0.08);
    try {
      sessionStorage.setItem(KEY, '1');
    } catch {}
    this.listeners.forEach((fn) => fn(true));
  }

  disable(): void {
    this.on = false;
    if (this.ctx && this.out) this.out.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05);
    try {
      sessionStorage.removeItem(KEY);
    } catch {}
    this.listeners.forEach((fn) => fn(false));
  }

  private send(node: AudioNode, dry = 1): void {
    const g = this.ctx!.createGain();
    g.gain.value = dry;
    node.connect(g).connect(this.out!);
    node.connect(this.wet!);
  }

  /** Sound one month of a stave: each voice at its height on the staff. */
  month(z: Partial<Record<VoiceId, number>>): void {
    if (!this.on || !this.ctx) return;
    const ctx = this.ctx;
    const now = ctx.currentTime;
    if (z.official !== undefined) {
      const f = pitch('official', z.official);
      if (!this.held || this.held.until < now) {
        const osc = ctx.createOscillator();
        const osc2 = ctx.createOscillator();
        osc.type = 'triangle';
        osc2.type = 'sine';
        osc.frequency.value = f;
        osc2.frequency.value = f * 2.003;
        const lp = ctx.createBiquadFilter();
        lp.type = 'lowpass';
        lp.frequency.value = 1400;
        const gain = ctx.createGain();
        gain.gain.value = 0;
        const g2 = ctx.createGain();
        g2.gain.value = 0.22;
        osc.connect(lp);
        osc2.connect(g2).connect(lp);
        lp.connect(gain);
        this.send(gain);
        osc.start();
        osc2.start();
        this.held = { osc, osc2, gain, until: 0 };
      }
      const h = this.held;
      h.osc.frequency.setTargetAtTime(f, now, 0.045);
      h.osc2.frequency.setTargetAtTime(f * 2.003, now, 0.045);
      h.gain.gain.cancelScheduledValues(now);
      h.gain.gain.setTargetAtTime(0.2, now, 0.05);
      h.gain.gain.setTargetAtTime(0, now + 0.3, 0.22);
      h.until = now + 1.6;
      window.setTimeout(() => {
        if (this.held === h && this.ctx && this.ctx.currentTime > h.until - 0.05) {
          h.osc.stop();
          h.osc2.stop();
          this.held = undefined;
        }
      }, 1700);
    }
    if (z.news !== undefined && now - (this.last.news ?? 0) > 0.085) {
      this.last.news = now;
      this.pluck(pitch('news', z.news), 'triangle', 0.16, 0.2);
    }
    if (z.search !== undefined && now - (this.last.search ?? 0) > 0.12) {
      this.last.search = now;
      this.pluck(pitch('search', z.search), 'sine', 0.08, 0.34);
    }
  }

  private pluck(freq: number, type: OscillatorType, level: number, decay: number): void {
    const ctx = this.ctx!;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    osc.type = type;
    osc.frequency.value = freq;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, now);
    gain.gain.linearRampToValueAtTime(level, now + 0.006);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + decay);
    osc.connect(gain);
    this.send(gain);
    osc.start(now);
    osc.stop(now + decay + 0.05);
  }

  /** Small interface sounds: a stave taken up, a page turned. */
  ui(kind: 'take' | 'turn'): void {
    if (!this.on || !this.ctx) return;
    const now = this.ctx.currentTime;
    if (now - (this.last[kind] ?? 0) < 0.08) return;
    this.last[kind] = now;
    if (kind === 'take') this.pluck(1174.66, 'sine', 0.035, 0.18);
    else {
      this.pluck(146.83, 'triangle', 0.14, 0.9);
      this.pluck(220, 'triangle', 0.1, 1.1);
      this.pluck(440, 'sine', 0.05, 1.3);
    }
  }
}

export const sound = new Sound();
