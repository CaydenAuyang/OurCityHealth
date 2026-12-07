// The live globe: one full-canvas triangle and one fragment shader that ray-casts
// a sphere and reads land from a texture. Loaded only after first paint, and only
// where WebGL works. City lights are HTML on top (front.ts), so they stay sharp,
// focusable and identical to the still image.
import { RAD } from '../lib/globe';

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
}

export interface GlobeGL {
  /** maxDpr caps device pixels per CSS pixel: 2 at rest, 1 for the dive, where everything moves too fast to need more. */
  resize(width: number, height: number, maxDpr?: number): void;
  draw(v: GlobeView): void;
  destroy(): void;
}

const VERT = `
attribute vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`;

// Colors are the tokens in tokens.css, as linear 0..1 values.
const FRAG = `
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
const vec3 OCEAN = vec3(0.063, 0.086, 0.188);
const vec3 LAND = vec3(0.118, 0.153, 0.290);
const vec3 COAST = vec3(0.290, 0.357, 0.560);
const vec3 GRID = vec3(0.170, 0.215, 0.380);
const vec3 HALO = vec3(0.290, 0.420, 0.760);
const vec3 DAY_OCEAN = vec3(0.855, 0.886, 0.933);
const vec3 DAY_LAND = vec3(0.953, 0.965, 0.980);
const vec3 DAY_COAST = vec3(0.667, 0.702, 0.773);

float gridLine(float deg, float step, float width) {
  float d = abs(mod(deg + 0.5 * step, step) - 0.5 * step);
  return 1.0 - smoothstep(0.0, width, d);
}

void main() {
  vec2 frag = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y) / uDpr;
  vec2 p = (frag - uCenter) / uR;
  p.y = -p.y;
  float d = length(p);
  float aa = 1.2 / uR;
  float halo = exp(-max(d - 1.0, 0.0) * 14.0) * 0.42 * (1.0 - smoothstep(1.05, 1.115, d)) * (1.0 - uDay);
  if (d > 1.0 + aa) {
    gl_FragColor = vec4(HALO * halo, halo);
    return;
  }
  float z = sqrt(max(0.0, 1.0 - d * d));
  float lat = asin(clamp(p.y * uLat0.y + z * uLat0.x, -1.0, 1.0));
  float lon = uLon0 + atan(p.x, z * uLat0.y - p.y * uLat0.x);
  vec2 uv = vec2(fract(lon / (2.0 * PI) + 0.5), 0.5 - lat / PI);
  vec4 t = texture2D(uLand, uv);
  float land = max(t.r, t.g);
  float coast = t.g;

  // The 10-degree grid, as on the still image. Its width is about one pixel wherever it is.
  float px = 1.0 / (uR * max(z, 0.12));
  float w = px / RADPERDEG;
  float g = max(gridLine(lat / RADPERDEG, 10.0, w), gridLine(lon / RADPERDEG, 10.0, w / max(cos(lat), 0.05)));
  g *= 0.55 * (1.0 - land * 0.6) * smoothstep(0.0, 0.25, z) * step(abs(lat / RADPERDEG), 80.0);

  vec3 night = mix(OCEAN, LAND, land);
  night = mix(night, GRID, g);
  night = mix(night, COAST, coast * 0.85);
  night *= mix(0.70, 1.0, pow(z, 0.5));
  night += HALO * pow(1.0 - z, 4.0) * 0.45;

  vec3 day = mix(DAY_OCEAN, DAY_LAND, land);
  day = mix(day, DAY_COAST, coast * 0.7);

  vec3 c = mix(night, day, uDay);
  float a = 1.0 - smoothstep(1.0 - aa, 1.0 + aa, d);
  gl_FragColor = vec4(c * a + HALO * halo * (1.0 - a), a + halo * (1.0 - a));
}
`.replace(/RADPERDEG/g, String(RAD.toFixed(10)));

function compile(gl: WebGLRenderingContext, type: number, src: string): WebGLShader | null {
  const s = gl.createShader(type);
  if (!s) return null;
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
    console.warn('[globe]', gl.getShaderInfoLog(s));
    return null;
  }
  return s;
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
export async function createGlobeGL(canvas: HTMLCanvasElement, landUrl: string): Promise<GlobeGL | null> {
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true, powerPreference: 'low-power' });
  if (!gl) return null;
  const vs = compile(gl, gl.VERTEX_SHADER, VERT);
  const fs = compile(gl, gl.FRAGMENT_SHADER, FRAG);
  const prog = gl.createProgram();
  if (!vs || !fs || !prog) return null;
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;
  gl.useProgram(prog);

  // One triangle that covers the canvas.
  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const aPos = gl.getAttribLocation(prog, 'aPos');
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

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

  const u = (n: string) => gl.getUniformLocation(prog, n);
  const uRes = u('uRes');
  const uCenter = u('uCenter');
  const uR = u('uR');
  const uLon0 = u('uLon0');
  const uLat0 = u('uLat0');
  const uDay = u('uDay');
  const uDpr = u('uDpr');
  gl.uniform1i(u('uLand'), 0);

  // Two device pixels per CSS pixel at most at rest: sharper than that costs fill rate for nothing.
  let dpr = 1;
  return {
    resize(width, height, maxDpr = 2) {
      dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      gl.viewport(0, 0, canvas.width, canvas.height);
    },
    draw(v) {
      gl.uniform2f(uRes, canvas.width, canvas.height);
      gl.uniform2f(uCenter, v.cx, v.cy);
      gl.uniform1f(uR, v.r);
      gl.uniform1f(uLon0, v.lon0 * RAD);
      gl.uniform2f(uLat0, Math.sin(v.lat0 * RAD), Math.cos(v.lat0 * RAD));
      gl.uniform1f(uDay, v.day);
      gl.uniform1f(uDpr, dpr);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    destroy() {
      gl.getExtension('WEBGL_lose_context')?.loseContext();
    },
  };
}
