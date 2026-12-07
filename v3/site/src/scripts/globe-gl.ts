// The live globe: Earth at night. One full-canvas triangle ray-casts the sphere
// and reads land from a texture; one batch of point sprites draws every city in
// the baseline layer as a light, sized by population. Loaded only after first
// paint, and only where WebGL works.
import { LIGHT_GLOW, RAD } from '../lib/globe';

export interface GlobeView {
  /** The longitude and latitude at the center of the globe, in degrees. */
  lon0: number;
  lat0: number;
  /** Center and radius in CSS pixels, from the canvas's top left. */
  cx: number;
  cy: number;
  r: number;
  /** 0 is night, 1 is day (the dive). */
  day: number;
  /** Multiplies the size of every light. In the dive the lights grow more slowly than the globe. */
  lightScale?: number;
}

export interface GlobeGL {
  /** maxDpr caps device pixels per CSS pixel: 2 at rest, 1 for the dive, where everything moves too fast to need more. */
  resize(width: number, height: number, maxDpr?: number): void;
  draw(v: GlobeView): void;
  destroy(): void;
}

/** Each light: longitude, latitude, core radius as a share of the globe's radius, page index or -1. */
export type Light = [number, number, number, number];

const SPHERE_VERT = `
attribute vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`;

const SPHERE_FRAG = `
precision highp float;
uniform vec2 uRes;
uniform vec2 uCenter;
uniform float uR;
uniform float uLon0;
uniform vec2 uLat0;
uniform float uDay;
uniform float uDpr;
uniform sampler2D uLand;

const float PI = 3.14159265;
const vec3 OCEAN = vec3(0.027, 0.039, 0.090);
const vec3 LAND = vec3(0.055, 0.075, 0.157);
const vec3 DAY_OCEAN = vec3(0.855, 0.886, 0.933);
const vec3 DAY_LAND = vec3(0.953, 0.965, 0.980);
const vec3 DAY_COAST = vec3(0.667, 0.702, 0.773);

void main() {
  vec2 frag = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y) / uDpr;
  vec2 p = (frag - uCenter) / uR;
  p.y = -p.y;
  float d = length(p);
  float aa = 1.2 / uR;
  if (d > 1.0 + aa) discard;
  float z = sqrt(max(0.0, 1.0 - d * d));
  float lat = asin(clamp(p.y * uLat0.y + z * uLat0.x, -1.0, 1.0));
  float lon = uLon0 + atan(p.x, z * uLat0.y - p.y * uLat0.x);
  vec2 uv = vec2(fract(lon / (2.0 * PI) + 0.5), 0.5 - lat / PI);
  vec4 t = texture2D(uLand, uv);
  float land = max(t.r, t.g);

  // Night: the land is only just there; the lights do the work. The rim darkens, with no glow.
  vec3 night = mix(OCEAN, LAND, land) * mix(0.45, 1.0, smoothstep(0.0, 0.55, z));
  vec3 day = mix(mix(DAY_OCEAN, DAY_LAND, land), DAY_COAST, t.g * 0.7);
  vec3 c = mix(night, day, uDay);
  float a = 1.0 - smoothstep(1.0 - aa, 1.0 + aa, d);
  gl_FragColor = vec4(c * a, a);
}
`;

// A light: projected like the sphere, culled on the far side, faded at the rim.
const LIGHT_VERT = `
attribute vec4 aLight;
uniform vec2 uRes;
uniform vec2 uCenter;
uniform float uR;
uniform float uLon0;
uniform vec2 uLat0;
uniform float uDpr;
uniform float uGrow;
varying float vFade;
varying float vRing;
const float RADPERDEG = ${RAD.toFixed(10)};
void main() {
  float l = (aLight.x * RADPERDEG) - uLon0;
  float p = aLight.y * RADPERDEG;
  float cp = cos(p);
  float x = cp * sin(l);
  float y = uLat0.y * sin(p) - uLat0.x * cp * cos(l);
  float z = uLat0.x * sin(p) + uLat0.y * cp * cos(l);
  vec2 px = uCenter + vec2(x, -y) * uR;
  vec2 clip = (px / (uRes / uDpr)) * 2.0 - 1.0;
  gl_Position = z > 0.0 ? vec4(clip.x, -clip.y, 0.0, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);
  float size = aLight.z * uR * ${LIGHT_GLOW.toFixed(1)} * 2.0 * uGrow;
  gl_PointSize = clamp(size, 2.0, 120.0) * uDpr;
  vFade = smoothstep(0.0, 0.2, z);
  vRing = aLight.w >= 0.0 ? 1.0 : 0.0;
}
`;

const LIGHT_FRAG = `
precision mediump float;
uniform float uDay;
varying float vFade;
varying float vRing;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float k = d * ${LIGHT_GLOW.toFixed(1)};
  float core = 1.0 - smoothstep(0.55, 1.0, k);
  float glow = exp(-k * k * 0.32) * 0.55 + exp(-k * 0.9) * 0.22;
  vec3 c = vec3(1.0, 0.957, 0.839) * core + vec3(1.0, 0.62, 0.20) * glow;
  // A ringed light has its own page.
  float ring = vRing * (1.0 - smoothstep(0.0, 0.07, abs(d - 0.5))) * 0.5;
  c += vec3(1.0, 0.816, 0.541) * ring;
  float a = clamp(core + glow + ring, 0.0, 1.0) * vFade * (1.0 - uDay);
  gl_FragColor = vec4(c * vFade * (1.0 - uDay), a);
}
`;

function program(gl: WebGLRenderingContext, vsSrc: string, fsSrc: string): WebGLProgram | null {
  const make = (type: number, src: string) => {
    const s = gl.createShader(type);
    if (!s) return null;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      console.warn('[globe]', gl.getShaderInfoLog(s));
      return null;
    }
    return s;
  };
  const vs = make(gl.VERTEX_SHADER, vsSrc);
  const fs = make(gl.FRAGMENT_SHADER, fsSrc);
  const prog = gl.createProgram();
  if (!vs || !fs || !prog) return null;
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  return gl.getProgramParameter(prog, gl.LINK_STATUS) ? prog : null;
}

/** Draws the land texture from the build's SVG. Red is land, green the coastline. */
async function landImage(url: string): Promise<HTMLCanvasElement> {
  const img = new Image();
  img.decoding = 'async';
  img.src = url;
  await img.decode();
  const c = document.createElement('canvas');
  c.width = 2048;
  c.height = 1024;
  const ctx = c.getContext('2d');
  if (!ctx) throw new Error('no 2d context');
  ctx.drawImage(img, 0, 0, c.width, c.height);
  return c;
}

/** Resolves to null where WebGL is off or fails, so the still image stays. */
export async function createGlobeGL(canvas: HTMLCanvasElement, landUrl: string, lights: Light[]): Promise<GlobeGL | null> {
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true, powerPreference: 'low-power' });
  if (!gl) return null;
  const sphere = program(gl, SPHERE_VERT, SPHERE_FRAG);
  const dots = program(gl, LIGHT_VERT, LIGHT_FRAG);
  if (!sphere || !dots) return null;

  const tri = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, tri);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const pts = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, pts);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(lights.flat()), gl.STATIC_DRAW);

  let land: HTMLCanvasElement;
  try {
    land = await landImage(landUrl);
  } catch {
    return null;
  }
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, land);
  // Linear without mipmaps: no seam where longitude wraps, and the texture is
  // never shrunk by much at the sizes the globe is drawn.
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  const loc = (prog: WebGLProgram, names: string[]) => Object.fromEntries(names.map((n) => [n, gl.getUniformLocation(prog, n)]));
  const common = ['uRes', 'uCenter', 'uR', 'uLon0', 'uLat0', 'uDay', 'uDpr'];
  const uS = loc(sphere, [...common, 'uLand']);
  const uL = loc(dots, [...common, 'uGrow']);
  const aPos = gl.getAttribLocation(sphere, 'aPos');
  const aLight = gl.getAttribLocation(dots, 'aLight');
  gl.useProgram(sphere);
  gl.uniform1i(uS.uLand, 0);
  gl.enable(gl.BLEND);

  let dpr = 1;
  const set = (u: Record<string, WebGLUniformLocation | null>, v: GlobeView) => {
    gl.uniform2f(u.uRes, canvas.width, canvas.height);
    gl.uniform2f(u.uCenter, v.cx, v.cy);
    gl.uniform1f(u.uR, v.r);
    gl.uniform1f(u.uLon0, v.lon0 * RAD);
    gl.uniform2f(u.uLat0, Math.sin(v.lat0 * RAD), Math.cos(v.lat0 * RAD));
    gl.uniform1f(u.uDay, v.day);
    gl.uniform1f(u.uDpr, dpr);
  };
  return {
    resize(width, height, maxDpr = 2) {
      dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      gl.viewport(0, 0, canvas.width, canvas.height);
    },
    draw(v) {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);

      gl.useProgram(sphere);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindBuffer(gl.ARRAY_BUFFER, tri);
      gl.enableVertexAttribArray(aPos);
      gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
      set(uS, v);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disableVertexAttribArray(aPos);

      if (v.day < 1) {
        gl.useProgram(dots);
        // Lights add up where they crowd, as lights do.
        gl.blendFunc(gl.ONE, gl.ONE);
        gl.bindBuffer(gl.ARRAY_BUFFER, pts);
        gl.enableVertexAttribArray(aLight);
        gl.vertexAttribPointer(aLight, 4, gl.FLOAT, false, 0, 0);
        set(uL, v);
        gl.uniform1f(uL.uGrow, v.lightScale ?? 1);
        gl.drawArrays(gl.POINTS, 0, lights.length);
        gl.disableVertexAttribArray(aLight);
      }
    },
    destroy() {
      gl.getExtension('WEBGL_lose_context')?.loseContext();
    },
  };
}
