// The circuit, drawn from the log of a simulated drive (see drive.py). render.js opens this in headless Chromium.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { Tree } from '@dgreenheck/ez-tree';

let seed = 7;
const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const T = await (await fetch('/data/track.json')).json();
const N = T.n, mod = (i) => ((i % N) + N) % N;
const lerpA = (a, s) => { const i = Math.floor(s), f = s - i; return a[mod(i)] * (1 - f) + a[mod(i + 1)] * f; };
const lerpP = (a, s, k) => { const i = Math.floor(s), f = s - i; return a[mod(i)][k] * (1 - f) + a[mod(i + 1)][k] * f; };
// s metres round the lap, lat metres right of the centreline -> world (x east, y up, z south)
const at = (s, lat, up = 0) => new THREE.Vector3(lerpP(T.c, s, 0) + lerpP(T.nrm, s, 0) * lat, lerpA(T.h, s) + up,
  -(lerpP(T.c, s, 1) + lerpP(T.nrm, s, 1) * lat));

const W = +(new URLSearchParams(location.search).get('w') || 1920), H = Math.round(W * 9 / 16);
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.92;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const HAZE = new THREE.Color(0xb9c9d6);
scene.fog = new THREE.FogExp2(HAZE, 0.00085);
const camera = new THREE.PerspectiveCamera(58, 16 / 9, 0.05, 6000);
const SUN = new THREE.Vector3(-0.55, 0.62, 0.45).normalize();
const sun = new THREE.DirectionalLight(0xfff0d8, 3.6);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.05;
Object.assign(sun.shadow.camera, { left: -48, right: 48, top: 48, bottom: -48, near: 1, far: 400 });
scene.add(sun, sun.target, new THREE.HemisphereLight(0xc6dcf0, 0x5d6a45, 0.75));

const tex = (w, h, draw, rep = true) => {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
};
const noiseTex = (base, amp, w = 512) => tex(w, w, (g) => {
  const d = g.createImageData(w, w);
  for (let i = 0; i < w * w; i++) { const n = (rnd() + rnd() - 1) * amp; for (let k = 0; k < 3; k++) d.data[4 * i + k] = base[k] + n; d.data[4 * i + 3] = 255; }
  g.putImageData(d, 0, 0);
});

// ---- sky: a painted dome with soft clouds, drawn once
{
  const rt = new THREE.WebGLRenderTarget(4096, 1024, { type: THREE.HalfFloatType, generateMipmaps: false });
  const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    vertexShader: 'varying vec2 u; void main(){u=uv; gl_Position=vec4(position.xy,0.,1.);}',
    uniforms: { sun: { value: SUN } },
    fragmentShader: `varying vec2 u; uniform vec3 sun;
      float h(vec3 p){p=fract(p*.3183+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
      float n(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
        return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),
        mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
      float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<7;i++){s+=a*n(p);p=p*2.03+vec3(3.1,1.7,9.2);a*=.5;}return s;}
      void main(){ float az=u.x*6.28318, el=u.y*1.5708; vec3 d=vec3(cos(el)*cos(az),sin(el),cos(el)*sin(az));
        vec3 c=mix(vec3(.62,.74,.84),vec3(.13,.32,.62),pow(clamp(d.y*1.25,0.,1.),.55));
        float s=max(dot(d,sun),0.); c+=vec3(1.,.85,.6)*(pow(s,8.)*.18+pow(s,90.)*.5);
        vec3 p=vec3(d.xz/(d.y+.16)*1.15,0.); float f=fbm(p*1.3+vec3(0,0,4.)), g=fbm(p*1.3+vec3(sun.x,sun.z,0.)*.16+vec3(0,0,4.));
        float m=smoothstep(.47,.72,f)*smoothstep(.0,.16,d.y+.02); float lit=clamp(.72+(f-g)*2.6,.45,1.15);
        c=mix(c,vec3(1.,.985,.96)*lit*1.05,m*.92); gl_FragColor=vec4(c,1.);}` }));
  q.frustumCulled = false; const s2 = new THREE.Scene(); s2.add(q);
  const tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping;
  renderer.setRenderTarget(rt); renderer.render(s2, camera); renderer.setRenderTarget(null); renderer.toneMapping = tm;
  rt.texture.wrapS = THREE.RepeatWrapping; rt.texture.minFilter = rt.texture.magFilter = THREE.LinearFilter;
  const dome = new THREE.Mesh(new THREE.SphereGeometry(5000, 64, 32), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, uniforms: { t: { value: rt.texture } },
    vertexShader: 'varying vec3 d; void main(){d=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `varying vec3 d; uniform sampler2D t; void main(){ vec3 q=normalize(d); float az=atan(q.z,q.x)/6.28318;
      gl_FragColor=vec4(textureGrad(t,vec2(fract(az),clamp(asin(q.y)/1.5708,.002,.998)),vec2(0),vec2(0)).rgb,1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }` }));
  dome.name = 'dome'; dome.renderOrder = -10; scene.add(dome);
}
const hdr = await new HDRLoader().loadAsync('/data/quarry_01_1k.hdr');
hdr.mapping = THREE.EquirectangularReflectionMapping;
scene.environment = new THREE.PMREMGenerator(renderer).fromEquirectangular(hdr).texture; scene.environmentIntensity = 0.55;

// ---- ground
// how far each spot is from the circuit, and the circuit's height there, on a 6 m grid
const xs = T.c.map((p) => p[0]), ys = T.c.map((p) => p[1]);
const PAD = 420, CELL = 6, x0 = Math.min(...xs) - PAD, y0 = Math.min(...ys) - PAD;
const GX = Math.ceil((Math.max(...xs) + PAD - x0) / CELL), GY = Math.ceil((Math.max(...ys) + PAD - y0) / CELL);
const dist = new Float32Array(GX * GY).fill(1e9), hgt = new Float32Array(GX * GY);
{
  const wsum = new Float64Array(GX * GY), hsum = new Float64Array(GX * GY);
  for (let i = 0; i < N; i += 6) {
    const cx = (T.c[i][0] - x0) / CELL, cy = (T.c[i][1] - y0) / CELL, R = Math.ceil(PAD / CELL);
    for (let y = Math.max(0, Math.floor(cy - R)); y < Math.min(GY, cy + R); y++) for (let x = Math.max(0, Math.floor(cx - R)); x < Math.min(GX, cx + R); x++) {
      const d2 = ((x - cx) ** 2 + (y - cy) ** 2) * CELL * CELL, k = y * GX + x, w = 1 / (d2 * d2 + 400);
      if (d2 < dist[k]) dist[k] = d2; wsum[k] += w; hsum[k] += w * T.h[i];
    }
  }
  for (let k = 0; k < dist.length; k++) { dist[k] = Math.sqrt(dist[k]); hgt[k] = wsum[k] ? hsum[k] / wsum[k] : 0; }
}
const grid = (a, x, y) => { const gx = Math.min(GX - 1.01, Math.max(0, (x - x0) / CELL)), gy = Math.min(GY - 1.01, Math.max(0, (y - y0) / CELL)), i = Math.floor(gx), j = Math.floor(gy), f = gx - i, g = gy - j;
  return (a[j * GX + i] * (1 - f) + a[j * GX + i + 1] * f) * (1 - g) + (a[(j + 1) * GX + i] * (1 - f) + a[(j + 1) * GX + i + 1] * f) * g; };
const hill = (x, y) => 7 * Math.sin(x * 0.0071 + 1) * Math.cos(y * 0.0063) + 4 * Math.sin(x * 0.019) * Math.sin(y * 0.017 + 2);
const ground = (x, y) => { const d = grid(dist, x, y), far = Math.min(1, Math.max(0, (d - 26) / 160)); return grid(hgt, x, y) - 0.22 - 0.5 * Math.min(1, Math.max(0, (12 - d) / 4)) + far * (hill(x, y) + 9 + d * 0.03); };
const grassMap = await new THREE.TextureLoader().loadAsync('/data/grasslight-big.jpg');
grassMap.wrapS = grassMap.wrapT = THREE.RepeatWrapping; grassMap.colorSpace = THREE.SRGBColorSpace; grassMap.anisotropy = 16;
const grassMat = new THREE.MeshLambertMaterial({ map: grassMap, vertexColors: true });
{
  const g = new THREE.BufferGeometry(), p = [], c = [], u = [], ix = [];
  for (let j = 0; j < GY; j++) for (let i = 0; i < GX; i++) {
    const x = x0 + i * CELL, y = y0 + j * CELL, m = 0.78 + 0.16 * Math.sin(x * 0.021) * Math.sin(y * 0.027) + 0.1 * rnd(), f = Math.min(1, Math.max(0, (dist[j * GX + i] - 34) / 14));
    p.push(x, ground(x, y), -y); c.push(m * (0.92 - 0.50 * f), m * (0.74 - 0.38 * f), m * (0.95 - 0.5 * f)); u.push(x / 7, y / 7);
    if (i && j && dist[j * GX + i] < PAD - 10) { const a = j * GX + i, b = a - 1, d = a - GX, e = d - 1; ix.push(e, d, b, b, d, a); }
  }
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); g.setIndex(ix); g.computeVertexNormals();
  const m = new THREE.Mesh(g, grassMat); m.receiveShadow = true; scene.add(m);
}
// a strip along the circuit: rows(s) gives [lat, up, r, g, b] across it
function strip(rows, mat, { step = 2, from = 0, to = N, uv = (lat, s) => [lat / 4, s / 4], shadow = true } = {}) {
  const p = [], c = [], u = [], ix = []; let w = 0, k = 0;
  for (let s = from; s <= to; s += step, k++) {
    const r = rows(s); w = r.length;
    for (const [lat, up, cr, cg, cb] of r) { const v = at(s, lat, up); p.push(v.x, v.y, v.z); c.push(cr, cg, cb); u.push(...uv(lat, s, up)); }
    if (k) for (let q = 1; q < w; q++) { const a = k * w + q, b = a - 1, d = a - w, e = d - 1; ix.push(e, d, b, b, d, a); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); g.setIndex(ix); g.computeVertexNormals();
  const m = new THREE.Mesh(g, mat); m.receiveShadow = shadow; scene.add(m); return m;
}
const wr = (s) => lerpA(T.wr, s), wl = (s) => lerpA(T.wl, s), kk = (s) => lerpA(T.k, s);
const broad = (s, r) => { let m = 0; for (let q = -r; q <= r; q += 10) { const v = kk(s + q); if (Math.abs(v) > Math.abs(m)) m = v; } return m; };
const K40 = [], K90 = []; for (let i = 0; i < N; i += 2) { K40[i] = K40[i + 1] = broad(i, 40); K90[i] = K90[i + 1] = broad(i, 90); }
const k40 = (s) => K40[mod(Math.floor(s))], k90 = (s) => K90[mod(Math.floor(s))];
// verges: level with the road, then easing down onto the ground
for (const side of [-1, 1]) strip((s) => { const e = side > 0 ? wr(s) : wl(s), out = [];
  for (const [d, u] of [[0, -0.03], [2, -0.05], [6, -0.1], [12, -0.2], [20, -0.42]]) { const v = 0.84 + 0.1 * Math.sin(s * 0.05 + d); out.push([side * (e + d), u, 0.92 * v, 0.74 * v, 0.95 * v]); }
  return side > 0 ? out : out.reverse(); }, grassMat, { step: 4, uv: (lat, s) => [lat / 7, s / 7] });
// asphalt, darker where the cars run
const road = noiseTex([128, 128, 132], 62, 1024);
const roadMat = new THREE.MeshStandardMaterial({ map: road, vertexColors: true, roughness: 0.86, metalness: 0, envMapIntensity: 0.6 });
strip((s) => { const a = -wl(s), b = wr(s), L = lerpA(T.lat, s), n = 16, out = [];
  const patch = 0.03 * Math.sin(Math.floor(s / 170) * 7.7), wear = 0.13 + Math.min(0.13, Math.abs(k40(s)) * 6);
  for (let q = 0; q <= n; q++) { const lat = a + (b - a) * q / n, d = (lat - L) / 1.9, v = 0.52 + patch - wear * Math.exp(-d * d) + 0.02 * Math.sin(lat * 2.3 + s * 0.02); out.push([lat, 0, v, v, v * 1.015]); }
  return out; }, roadMat, { step: 2, uv: (lat, s) => [lat / 3.2, s / 5] });
const flat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.75, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
for (const side of [-1, 1]) strip((s) => { const e = side > 0 ? wr(s) : wl(s), v = 0.86; const o = [[side * (e - 0.28), 0.012, v, v, v], [side * (e - 0.1), 0.012, v, v, v]]; return side > 0 ? o : o.reverse(); }, flat);
// kerbs at the inside of corners and the outside of their entry and exit; run-off beyond the outside
const runs = (test) => { const out = []; let a = null; for (let s = 0; s <= N; s += 2) { const t = s < N && test(s); if (t && a === null) a = s; if (!t && a !== null) { if (s - a > 14) out.push([a, s]); a = null; } } return out; };
const kerbMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, flatShading: false });
for (const side of [-1, 1]) {
  for (const [a, b] of runs((s) => side * k40(s) > 0.0055 || (-side * k90(s) > 0.0075 && -side * k40(s) < 0.02))) {
    const p = [], c = [], u = [], ix = [];
    for (let s = a, k = 0; s < b; s += 1.2, k++) { const red = k % 2, col = red ? [0.62, 0.035, 0.03] : [0.86, 0.86, 0.84], t = Math.min(1, (s - a) / 5, (b - s) / 5);
      for (const q of [s, Math.min(b, s + 1.2)]) for (const [d, h] of [[-0.05, 0.015], [0.5, 0.055], [1.15, 0.075], [1.3, -0.04]]) { const e = side > 0 ? wr(q) : wl(q), v = at(q, side * (e + d), Math.max(-0.04, h * t)); p.push(v.x, v.y, v.z); c.push(...col); u.push(0, 0); }
      const o = k * 8; for (let q = 0; q < 3; q++) { const e = o + q, d = e + 1, f = e + 4, g = e + 5; side > 0 ? ix.push(e, d, f, f, d, g) : ix.push(e, f, d, f, g, d); } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); g.setIndex(ix); g.computeVertexNormals();
    const m = new THREE.Mesh(g, kerbMat); m.receiveShadow = true; scene.add(m);
  }
  const off = new THREE.MeshStandardMaterial({ map: noiseTex([150, 148, 146], 40), vertexColors: true, roughness: 0.95 });
  for (const [a, b] of runs((s) => -side * k90(s) > 0.008)) strip((s) => { const e = side > 0 ? wr(s) : wl(s), t = Math.min(1, (s - a) / 40, (b - s) / 40), w = 1.4 + 13 * t;
    const o = [[side * (e + 1.2), -0.02, 0.62, 0.62, 0.64], [side * (e + 1.2 + w * 0.5), -0.05, 0.60, 0.60, 0.62], [side * (e + 1.2 + w), -0.09, 0.58, 0.58, 0.6]]; return side > 0 ? o : o.reverse(); }, off, { from: a, to: b, step: 2 });
}
// barriers with a catch fence behind
const setback = (s, side) => { const o = Math.max(0, -side * k90(s)); return (side > 0 ? wr(s) : wl(s)) + 7.5 + Math.min(12, o * 900); };
const SB = { '-1': [], 1: [] }; for (const side of [-1, 1]) { for (let i = 0; i < N; i++) SB[side][i] = setback(i, side); for (let r = 0; r < 3; r++) { const a = SB[side], o = []; let sum = 0; for (let q = -30; q < 30; q++) sum += a[mod(q)]; for (let i = 0; i < N; i++) { o[i] = sum / 60; sum += a[mod(i + 30)] - a[mod(i - 30)]; } SB[side] = o; } }
const clearOf = (s, lat) => { const v = at(s, lat); const d = grid(dist, v.x, -v.z); return d > Math.abs(lat) * 0.72; };   // not across another piece of road
const armco = tex(256, 128, (g, w, h) => { for (let y = 0; y < h; y++) { const q = Math.abs(Math.sin(y / h * Math.PI * 3)); g.fillStyle = `rgb(${120 + 90 * q},${124 + 90 * q},${128 + 90 * q})`; g.fillRect(0, y, w, 1); } g.fillStyle = 'rgba(40,44,48,.55)'; g.fillRect(0, 0, 7, h); });
const fence = tex(128, 128, (g, w) => { g.clearRect(0, 0, w, w); g.strokeStyle = 'rgba(150,158,164,.85)'; g.lineWidth = 2; for (let q = 0; q <= w; q += 16) { g.beginPath(); g.moveTo(q, 0); g.lineTo(q, w); g.moveTo(0, q); g.lineTo(w, q); g.stroke(); } });
const armMat = new THREE.MeshStandardMaterial({ map: armco, roughness: 0.45, metalness: 0.55, side: THREE.DoubleSide });
const fenMat = new THREE.MeshBasicMaterial({ map: fence, transparent: true, opacity: 0.38, side: THREE.DoubleSide, depthWrite: false, fog: true });
const postG = new THREE.BoxGeometry(0.09, 3.6, 0.09), posts = [];
for (const side of [-1, 1]) for (const [a, b] of runs((s) => clearOf(s, side * SB[side][s % N]))) {
  const lat = (s) => side * SB[side][mod(Math.floor(s))];
  const wall = strip((s) => [[lat(s), -0.3, 1, 1, 1], [lat(s), 0.95, 1, 1, 1]], armMat, { from: a, to: b, step: 4, uv: (l, s, u) => [s / 4, u > 0 ? 1 : 0] }); wall.castShadow = true;
  strip((s) => [[lat(s) + side * 0.3, 0.8, 1, 1, 1], [lat(s) + side * 0.3, 3.3, 1, 1, 1]], fenMat, { from: a, to: b, step: 4, shadow: false, uv: (l, s, u) => [s / 1.2, u / 1.2] });
  for (let s = a; s < b; s += 4) posts.push(at(s, lat(s) + side * 0.32, 1.5));
}
{ const m = new THREE.InstancedMesh(postG, new THREE.MeshStandardMaterial({ color: 0x767d83, roughness: 0.6, metalness: 0.5 }), posts.length), M = new THREE.Matrix4(); posts.forEach((v, i) => m.setMatrixAt(i, M.makeTranslation(v.x, v.y, v.z))); m.castShadow = true; m.frustumCulled = false; scene.add(m); }
// tyre walls outside the tight corners
{ const cols = [[0.75, 0.05, 0.05], [0.9, 0.9, 0.9], [0.05, 0.16, 0.5]], m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, side: THREE.DoubleSide });
  for (const side of [-1, 1]) for (const [a, b] of runs((s) => -side * k40(s) > 0.012)) strip((s) => { const c = cols[Math.floor(s / 6) % 3], l = side * (SB[side][mod(s)] - 0.9); return [[l, -0.2, ...c], [l, 1.15, ...c], [l + side * 0.8, 1.15, ...c]]; }, m, { from: a, to: b, step: 2 }).castShadow = true; }
// braking boards
const board = (txt) => tex(128, 160, (g, w, h) => { g.fillStyle = '#f4f4f0'; g.fillRect(0, 0, w, h); g.strokeStyle = '#111'; g.lineWidth = 8; g.strokeRect(4, 4, w - 8, h - 8); g.fillStyle = '#111'; g.font = 'bold 66px Inter, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(txt, w / 2, h / 2 + 4); }, false);
const face = (obj, s) => { const a = at(s, 0), b = at(s - 5, 0); obj.lookAt(obj.position.x + b.x - a.x, obj.position.y, obj.position.z + b.z - a.z); };
for (const [apex, d0] of [[395, 75], [2419, 70], [3049, 60], [4913, 55], [6746, 60]]) for (const d of [150, 100, 50]) { const s = mod(apex - d0 - d + 30), side = kk(apex) > 0 ? -1 : 1, g = new THREE.Group();
  const p = new THREE.Mesh(new THREE.BoxGeometry(1.0, 1.25, 0.05), [0, 1, 2, 3, 4, 5].map((q) => new THREE.MeshStandardMaterial(q === 4 ? { map: board(String(d)), roughness: 0.6 } : { color: 0x222222 }))); p.position.y = 1.6; p.castShadow = true;
  const l = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1.2, 0.08), new THREE.MeshStandardMaterial({ color: 0x333333 })); l.position.y = 0.5; g.add(p, l); g.position.copy(at(s, side * ((side > 0 ? wr(s) : wl(s)) + 3.2))); face(g, s); scene.add(g); }
// pit straight: a stand with a crowd, pit building, start gantry
{ const crowd = tex(512, 256, (g, w, h) => { g.fillStyle = '#30343a'; g.fillRect(0, 0, w, h); const c = ['#c9402f', '#e8e4da', '#2b5ea8', '#e2b53c', '#444', '#7a8794', '#d7b79b', '#1f7a4d']; for (let y = 6; y < h; y += 14) for (let x = 0; x < w; x += 8) if (rnd() < 0.8) { g.fillStyle = c[Math.floor(rnd() * c.length)]; g.fillRect(x + rnd() * 3, y + rnd() * 3, 5, 8); g.fillStyle = '#d9b08c'; g.fillRect(x + 1 + rnd() * 2, y - 3, 3, 4); } });
  const crowdM = new THREE.MeshStandardMaterial({ map: crowd, roughness: 0.9, side: THREE.DoubleSide }), conc = new THREE.MeshStandardMaterial({ color: 0xa9adb0, roughness: 0.9, side: THREE.DoubleSide }), white = new THREE.MeshStandardMaterial({ color: 0xe9edf0, roughness: 0.5, side: THREE.DoubleSide }), glass = new THREE.MeshStandardMaterial({ color: 0x1b2731, roughness: 0.15, metalness: 0.4, side: THREE.DoubleSide });
  const stand = (a, b, side, d) => { const o = (s) => side * ((side > 0 ? wr(s) : wl(s)) + d), f = (s, r) => (side > 0 ? r : r.slice().reverse());
    strip((s) => f(s, [[o(s), 2.2, 1, 1, 1], [o(s) + side * 16, 10.5, 1, 1, 1]]), crowdM, { from: a, to: b, step: 8, uv: (l, s, u) => [s / 22, u / 10.5] }).castShadow = true;
    strip((s) => [[o(s), -1, 1, 1, 1], [o(s), 2.2, 1, 1, 1]], conc, { from: a, to: b, step: 8 }); strip((s) => [[o(s) + side * 1, 14.2, 1, 1, 1], [o(s) + side * 18, 15.6, 1, 1, 1]], white, { from: a, to: b, step: 8 }).castShadow = true;
    strip((s) => [[o(s) + side * 17, -1, 1, 1, 1], [o(s) + side * 17, 15.5, 1, 1, 1]], conc, { from: a, to: b, step: 8 }); };
  stand(-170, 190, -1, 15); stand(300, 420, -1, 27); stand(840, 960, -1, 22);
  const o = (s) => wr(s) + 24;
  for (const [u0, u1, m, i] of [[-1, 3.6, glass, 0], [3.6, 4.4, white, -1.2], [4.4, 7.4, glass, 0.6], [7.4, 8.3, white, -1.6]]) strip((s) => [[o(s) + i, u0, 1, 1, 1], [o(s) + i, u1, 1, 1, 1]], m, { from: -190, to: 180, step: 8 }).castShadow = true;
  strip((s) => [[o(s) - 1.6, 8.3, 1, 1, 1], [o(s) + 14, 8.3, 1, 1, 1]], white, { from: -190, to: 180, step: 8 });
  const G = new THREE.Group(), w = wr(12) + wl(12) + 11, beam = new THREE.Mesh(new THREE.BoxGeometry(w, 1.5, 0.7), new THREE.MeshStandardMaterial({ color: 0x10161d, roughness: 0.5 })); beam.position.y = 6.6; G.add(beam);
  for (const q of [-1, 1]) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.5, 7.4, 0.5), conc); l.position.set(q * w / 2, 3.3, 0); l.castShadow = true; G.add(l); }
  const sg = new THREE.Mesh(new THREE.PlaneGeometry(10, 1.2), new THREE.MeshBasicMaterial({ map: tex(1024, 124, (g, a, b) => { g.fillStyle = '#10161d'; g.fillRect(0, 0, a, b); g.fillStyle = '#eef3f7'; g.font = '700 76px Inter, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('SPA  ·  START', a / 2, b / 2 + 4); }, false) })); sg.position.set(0, 6.6, 0.37); G.add(sg);
  beam.castShadow = true; G.position.copy(at(12, 0)); face(G, 12); scene.add(G);
  strip((s) => { const o = []; for (let q = 0; q <= 12; q++) o.push([-wl(s) + (wl(s) + wr(s)) * q / 12, 0.013, 0.85, 0.85, 0.85]); return o; }, flat, { from: 2, to: 2.8, step: 0.4 }); }

// ---- forest: real tree models photographed from the side, then planted as crossed cards
{ const shot = async (preset, sd, ww, hh) => { const t = new Tree(); t.loadPreset(preset); t.options.seed = sd; t.generate(); await new Promise((r) => setTimeout(r, 700));
    const s = new THREE.Scene(); s.add(t, new THREE.HemisphereLight(0xf2f6fa, 0x8a9070, 3.0)); const l = new THREE.DirectionalLight(0xfff2dc, 3.2); l.position.set(-0.5, 0.8, 0.7); s.add(l);
    const b = new THREE.Box3().setFromObject(t), c = b.getCenter(new THREE.Vector3()), z = b.getSize(new THREE.Vector3()), hw = Math.max(z.x, z.y * ww / hh) / 2;
    const cam = new THREE.OrthographicCamera(-hw, hw, z.y / 2 * 1.02, -z.y / 2, 0.1, 1000); cam.position.set(c.x, c.y, c.z + 300); cam.lookAt(c);
    const rt = new THREE.WebGLRenderTarget(ww, hh, { samples: 4, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, colorSpace: THREE.SRGBColorSpace }); const tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping; renderer.setClearColor(0x2c3a1c, 0); renderer.setRenderTarget(rt); renderer.clear(); renderer.render(s, cam); renderer.setRenderTarget(null); renderer.toneMapping = tm;
    rt.texture.anisotropy = 8; return { t: rt.texture, ratio: 2 * hw / z.y }; };
  const kinds = [['Pine Large', 11, 512, 1024, 0.42], ['Pine Medium', 5, 512, 1024, 0.26], ['Ash Medium', 21, 768, 768, 0.12], ['Oak Medium', 9, 768, 768, 0.12], ['Aspen Medium', 3, 512, 1024, 0.08]];
  const stands = []; for (const [a, b, l] of [[-180, 200, -22], [-190, 190, 30], [290, 430, -36], [830, 970, -30]]) for (let q = a; q <= b; q += 20) { const v = at(q, l); stands.push([v.x, -v.z]); }
  const spots = kinds.map(() => []);
  for (let y = y0; y < y0 + GY * CELL; y += 7) for (let x = x0; x < x0 + GX * CELL; x += 7) { const X = x + rnd() * 7, Y = y + rnd() * 7, d = grid(dist, X, Y); if (d < 33 || d > 230) continue;
    if (stands.some(([a, b]) => (a - X) ** 2 + (b - Y) ** 2 < 62 ** 2)) continue;
    const thick = Math.sin(X * 0.0083 + 2) * Math.sin(Y * 0.0094) + 0.45 + (d - 33) * 0.012; if (thick < 0.25 || rnd() > (d < 70 ? 0.6 : 0.36)) continue;
    let r = rnd(), k = 0; while (k < kinds.length - 1 && (r -= kinds[k][4]) > 0) k++; spots[k].push([X, Y]); }
  for (let k = 0; k < kinds.length; k++) { const [name, sd, ww, hh] = kinds[k], { t, ratio } = await shot(name, sd, ww, hh);
    const a = new THREE.PlaneGeometry(ratio, 1), b = a.clone().rotateY(Math.PI / 2), g = mergeGeometries([a, b]).translate(0, 0.5, 0), nn = g.attributes.normal; for (let i = 0; i < nn.count; i++) nn.setXYZ(i, 0, 1, 0);
    const m = new THREE.InstancedMesh(g, new THREE.MeshLambertMaterial({ map: t, alphaTest: 0.45, side: THREE.DoubleSide }), spots[k].length), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), C = new THREE.Color();
    spots[k].forEach(([x, y], i) => { const h = (k < 2 ? 17 : 12) * (0.75 + 0.5 * rnd()), v = 0.62 + 0.3 * rnd(); M.compose(new THREE.Vector3(x, ground(x, y) - 0.3, -y), Q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rnd() * 6.28), new THREE.Vector3(h * (rnd() < 0.5 ? -1 : 1), h, h)); m.setMatrixAt(i, M); m.setColorAt(i, C.setRGB(v, v * (0.96 + 0.08 * rnd()), v * 0.9)); });
    m.castShadow = true; m.frustumCulled = false; scene.add(m); }
  window.trees = spots.map((s) => s.length); }

// ---- cars
const gltf = (await new GLTFLoader().loadAsync('/data/car.glb'));
function makeCar(color, inside) { const car = gltf.scene.clone(true), parts = {}; const paint = new THREE.MeshPhysicalMaterial({ color, roughness: 0.32, metalness: 0.25, clearcoat: 1, clearcoatRoughness: 0.06 });
  car.traverse((o) => { parts[o.name] = o; if (/^License|SteeringEmblem/.test(o.name) || (!inside && /^Interior|^Engine|HoodInterior|HoodUnder/.test(o.name))) o.visible = false; if (!o.isMesh) return; o.castShadow = !inside; o.receiveShadow = true; const n = o.material.name;
    if (/^Paint 1/.test(n)) o.material = paint; else if (/^Paint 2/.test(n)) o.material = new THREE.MeshPhysicalMaterial({ color: 0x14171b, roughness: 0.4, clearcoat: 0.6 });
    else if (n === 'Glass') { o.material = new THREE.MeshPhysicalMaterial({ color: 0x0b1116, transparent: true, opacity: inside ? 0.05 : 0.72, roughness: 0.04, metalness: 0.1, depthWrite: false }); o.castShadow = false; }
    else if (inside && /^Interior|Floormat|Dashboard/.test(n)) { const red = /^Interior 3/.test(n); o.material = o.material.clone(); o.material.color.set(red ? 0x30353b : 0x1b1e22); if (red) o.material.map = null; if (o.material.clearcoat) o.material.clearcoat = 0; if (/Dashboard/.test(n)) { o.material.emissive = new THREE.Color(0); o.material.emissiveMap = null; } }
    else if (n === 'Brakelight') { o.material = o.material.clone(); parts.brake = parts.brake || []; parts.brake.push(o.material); } });
  return { car, parts }; }
window.dbg = { gltf, THREE, scene, camera, renderer, at, makeCar };
window.api = { at, makeCar, T, N, camera, scene, sun, SUN, renderer, THREE, kk, W, H };
await import('/film.js');
window.ready = true;
