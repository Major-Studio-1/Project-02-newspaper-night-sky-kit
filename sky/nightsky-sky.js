/* Newspaper Night Sky: the sky engine (phase 2, December 2026). MIT License, (c) 2026 Haolong.

   The Telescope's sky (newspapers.icare.love/telescope.html) as one element any page can hold:

     <script type="module" src="nightsky-sky.js"></script>
     <night-sky src="sky.json" view="orbit" years="1776"></night-sky>

   It reads a sky file made from a Night Sky data pack (nightsky/skyfile.py), so the same sky can be drawn from this
   archive or from anyone's own data. Every story is a star: depth is time (the further away, the earlier), and the
   three arrangements are the Telescope's own: Place (the town where it was first printed), Topic (its wedge of the
   ring) and Orbit (its day of the year). The star placement, the shaders and the camera are ported from the Telescope,
   so this archive's sky is the site's sky. The tiers' key and the credit are drawn in the sky, by default.

   Attributes (all optional but src): view place|topic|orbit · years 1776 | 1771-1780 | all · now YYYY-MM-DD with
   lookback (years) · angle front|side · evidence all|reviewed · long on|off · min (newspapers, 2 or more) ·
   colour tier|region · theme dark|light · background solid|transparent · size (star size, %) · drift on|off ·
   labels on|off · interactive on|off · pixel-ratio. It sizes itself by its own box, never the window, and draws
   only when something changes or while it moves. It sets data-ready="1" and fires "nightsky-ready" once drawn. */
const LIB = new URL('./lib/three.module.js', import.meta.url).href;
let THREE = null;
const three = () => THREE ? Promise.resolve(THREE) : import(LIB).then(m => { THREE = m; THREE.ColorManagement.enabled = false; return m; });
const skies = new Map();   // src -> Promise of the sky file, shared by every element on the page
const loadSky = src => { const url = new URL(src, document.baseURI).href; if (!skies.has(url)) skies.set(url, fetch(url).then(r => { if (!r.ok) throw new Error(`${src}: ${r.status}`); return r.json(); })); return skies.get(url); };

const MS = 86400000, TAU = Math.PI * 2, YEAR = 365.2425, LZ = 6, FOV = 38, NEAR = 4.0, STAR_BASE = 1.1;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
// Inks and marks per theme. Dark is the site's; light is for white pages (the tiers' and regions' light colours were
// validated on #ffffff with the dataviz validator, 7 December 2026). A colour means one thing: warm is AI-reviewed,
// cool grey is matched; region colours only when colour="region".
const THEMES = {
  dark: {bg: '#050711', reviewed: '#ffe9c2', matched: '#aab6cf', long: '#7d8aa6', ink: '#edf2ff', ink2: '#8b98b5', frame: [58, 71, 102], now: [140, 207, 255], nowInk: '#cfe9ff',
         town: '#6f7d99', ring: [140, 207, 255], ringInk: '#c3cde3', month: '#a2afc8', track: '#3a4766', topicProv: '#7a87a2', region: 'color'},
  light: {bg: '#ffffff', reviewed: '#b06a12', matched: '#6b7894', long: '#9aa3b5', ink: '#141a26', ink2: '#5b6478', frame: [170, 178, 196], now: [29, 79, 154], nowInk: '#1d4f9a',
          town: '#8a94a8', ring: [29, 79, 154], ringInk: '#3a4458', month: '#5b6478', track: '#c9cfdb', topicProv: '#8a94a8', region: 'color_light'},
};
const READ = (sources) => ({place: ['map, north up'], topic: ['each wedge is one topic (? = provisional)', 'nearer its middle = more purely that topic', `toward the rim = more ${sources}`],
  orbit: ['around = time of year', `toward the rim = more ${sources}`]});
const MIX = {place: [1, 0, 0], topic: [0, 1, 0], orbit: [0, 0, 1]};
const ANGLES = {front: [0, 0], side: [.62, .2]};
const rgb = hex => { const n = parseInt(hex.slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

// ---- where each star sits in each arrangement (the Telescope's own rules: work/telescope.html, "Per-star cross-sections") ----
function crossSections(D) {
  const N = D.count, L = Math.max(1, D.topics.length), EPOCH = Date.parse(D.epoch + 'T00:00:00Z');
  const hash = (i, k) => { const s = Math.sin((i + 1) * k) * 43758.5453; return s - Math.floor(s); };
  const towns = D.towns, lats = towns.map(t => t.lat), lons = towns.map(t => t.lon);
  const COS = Math.cos(((D.map && D.map.lat) || (Math.min(...lats) + Math.max(...lats)) / 2) * Math.PI / 180);
  const lonC = (Math.min(...lons) + Math.max(...lons)) / 2, latC = (Math.min(...lats) + Math.max(...lats)) / 2;
  const MAPHALF = Math.max(...towns.map(t => Math.abs(t.lon - lonC) * COS), ...towns.map(t => Math.abs(t.lat - latC))) + .7;
  const mapXY = (lat, lon) => [(lon - lonC) * COS / MAPHALF, (lat - latC) / MAPHALF];
  const townBusy = new Map(towns.map(t => [t.lat + ',' + t.lon, t.stories])), busiest = Math.max(...towns.map(t => t.stories));
  const place = new Float32Array(N * 2), topic = new Float32Array(N * 2), orbit = new Float32Array(N * 2);
  const ringR = i => .3 + .6 * Math.min(1, Math.sqrt(Math.max(0, D.papers[i] - 2) / 12)) + (hash(i, 91.7) - .5) * .06;
  const FAMS = D.families || [], GAP = .6, WEDGE = TAU / (L + GAP * Math.max(1, FAMS.length));
  const famOf = k => D.topics[k] ? D.topics[k].family || 0 : 0;
  const wedgeA0 = k => (k + GAP * (famOf(k) + .5)) * WEDGE, wedgeMid = k => wedgeA0(k) + WEDGE / 2;
  const angDiff = (a, b) => { const d = (a - b) % TAU; return d > Math.PI ? d - TAU : d < -Math.PI ? d + TAU : d; };
  const famSpan = FAMS.map((f, j) => { const ks = D.topics.map((t, k) => t.family === j ? k : -1).filter(k => k >= 0); return ks.length ? [wedgeA0(ks[0]), wedgeA0(ks[ks.length - 1]) + WEDGE, ks] : null; });
  const purity = i => Math.min(1, Math.max(0, (D.tconf[i] - .2) / .55));
  for (let i = 0; i < N; i++) {
    const [mx, my] = mapXY(D.flat[i], D.flon[i]), spread = .025 + .045 * Math.sqrt((townBusy.get(D.flat[i] + ',' + D.flon[i]) || 1) / busiest);
    const a = TAU * hash(i, 12.9898), rr = spread * Math.sqrt(hash(i, 78.233));
    place[i * 2] = mx + rr * Math.cos(a); place[i * 2 + 1] = my + rr * Math.sin(a);
    const k = D.topic[i], r = ringR(i);
    let tt;
    if (k >= 0) {
      const k2 = D.topic2[i], side = k2 >= 0 && k2 !== k ? Math.sign(angDiff(wedgeMid(k2), wedgeMid(k))) || 1 : hash(i, 5.7) < .5 ? -1 : 1;
      const off = (hash(i, 4.1) - .5) * .16 + side * (1 - purity(i)) * (.25 + .7 * hash(i, 7.3));
      tt = wedgeMid(k) + Math.max(-.92, Math.min(.92, off)) * WEDGE / 2;
    } else tt = TAU * hash(i, 4.1);
    topic[i * 2] = r * Math.sin(tt); topic[i * 2 + 1] = r * Math.cos(tt);
    const dt = new Date(EPOCH + D.first[i] * MS), y = dt.getUTCFullYear(), jan1 = Date.UTC(y, 0, 1), doy = (dt - jan1) / (Date.UTC(y + 1, 0, 1) - jan1);
    orbit[i * 2] = r * Math.sin(TAU * doy); orbit[i * 2 + 1] = r * Math.cos(TAU * doy);
  }
  return {place, topic, orbit, mapXY, famSpan, wedgeA0, wedgeMid, WEDGE, EPOCH};
}

const VERTEX = `
  attribute vec3 aColor; attribute vec3 aRegC; attribute float aSize; attribute float aKind; attribute vec2 aPlace; attribute vec2 aTopic; attribute vec2 aOrbit;
  uniform float uNow, uSpan, uLZ, uCross, uMin, uPR, uScale, uRef, uRegW; uniform vec3 uMix, uShow;
  varying vec3 vColor; varying float vAlpha, vSize;
  void main() {
    float day = position.x, papers = position.z, age = uNow - day;
    float shown = (aKind > 1.5 ? uShow.z : aKind > 0.5 ? uShow.x : uShow.y) * step(uMin - 0.5, papers);
    float fade = smoothstep(0.0, uSpan * 0.012, age) * (1.0 - smoothstep(uSpan * 0.8, uSpan, age));
    vec2 xy = (aPlace * uMix.x + aTopic * uMix.y + aOrbit * uMix.z) * uCross;
    vec4 mv = modelViewMatrix * vec4(xy, -age / uSpan * uLZ, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = shown * fade > 0.0 ? aSize * uScale * uPR * min(uRef / -mv.z, ${NEAR.toFixed(2)}) : 0.0;
    vSize = gl_PointSize;
    vColor = mix(aColor, aRegC, uRegW);
    vAlpha = shown * fade * (0.8 + 0.2 * clamp((papers - 2.0) / 9.0, 0.0, 1.0));
  }`;
const STAR = `float r = length(gl_PointCoord - 0.5) * 2.0; if (r > 1.0) discard;
  float cr = (1.4 * uUI + 0.05 * vSize) / max(vSize * 0.5, 1.0), core = exp(-r * r / (cr * cr)), glow = exp(-r * r * 5.0) * 0.18, a = (core + glow) * vAlpha;`;

class NightSky extends HTMLElement {
  static get observedAttributes() { return ['view', 'years', 'now', 'lookback', 'angle', 'evidence', 'long', 'min', 'colour', 'color', 'theme', 'background', 'size', 'drift', 'labels', 'interactive', 'pixel-ratio']; }
  constructor() {
    super();
    const root = this.attachShadow({mode: 'open'});
    root.innerHTML = `<style>
      :host{display:block;position:relative;aspect-ratio:16/9;min-height:160px;overflow:hidden;contain:content;background:var(--night-sky-bg,transparent);touch-action:pan-y}
      canvas{position:absolute;inset:0;width:100%;height:100%;display:block}
      .ov{pointer-events:none}
      p{position:absolute;inset:auto 1em 1em 1em;margin:0;font:13px/1.4 system-ui,sans-serif;color:#8b98b5}
    </style><canvas class="gl" aria-hidden="true"></canvas><canvas class="ov" aria-hidden="true"></canvas><p hidden></p>`;
    this._gl = root.querySelector('.gl'); this._ov = root.querySelector('.ov'); this._msg = root.querySelector('p');
    this.ready = new Promise(r => { this._readyResolve = r; });
    this._cam = {yaw: 0, pitch: 0, dist: 8, tx: 0, ty: 0, tz: -LZ * .42};
    this._mix = [1, 0, 0];
    this._raf = 0; this._dirty = true; this._visible = true;
  }
  connectedCallback() { if (!this._started) { this._started = true; this._start().catch(e => this._fail(e)); } else this._kick(); }
  disconnectedCallback() { this._io && this._io.disconnect(); this._ro && this._ro.disconnect(); cancelAnimationFrame(this._raf); this._raf = 0; }
  attributeChangedCallback() { if (this._D) { this._applyState(false); this._kick(); } }
  _fail(e) { this._msg.hidden = false; this._msg.textContent = 'The night sky could not be drawn here: ' + (e && e.message || e); this.dataset.ready = 'error'; this._readyResolve(false); }
  _a(name, fallback) { const v = this.getAttribute(name); return v === null || v === '' ? fallback : v; }

  async _start() {
    const src = this.getAttribute('src'); if (!src) throw new Error('no src');
    const [T, D] = await Promise.all([three(), loadSky(src)]);
    this._D = D; this._T = T; this._N = D.count; this._maxDay = Math.max(...D.last);
    this._x = crossSections(D);
    let renderer;
    try { renderer = new T.WebGLRenderer({canvas: this._gl, antialias: false, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true}); }
    catch { throw new Error('this browser cannot draw WebGL'); }
    renderer.setClearColor(0x000000, 0);
    this._renderer = renderer;
    this._scene = new T.Scene(); this._camera = new T.PerspectiveCamera(FOV, 1, .05, 80);
    const N = this._N, pos = new Float32Array(N * 3), size = new Float32Array(N), kind = new Float32Array(N);
    for (let i = 0; i < N; i++) {
      pos[i * 3] = D.first[i]; pos[i * 3 + 2] = D.papers[i];
      size[i] = 2 + 2.6 * Math.sqrt(Math.max(D.papers[i] - 1, 0)) * (D.kind[i] ? 1.35 : 1); kind[i] = D.kind[i] ? 1 : D.long[i] ? 2 : 0;
    }
    const geo = new T.BufferGeometry(), attr = (n, a, k) => geo.setAttribute(n, new T.BufferAttribute(a, k));
    attr('position', pos, 3); attr('aSize', size, 1); attr('aKind', kind, 1); attr('aPlace', this._x.place, 2); attr('aTopic', this._x.topic, 2); attr('aOrbit', this._x.orbit, 2);
    attr('aColor', new Float32Array(N * 3), 3); attr('aRegC', new Float32Array(N * 3), 3);
    this._geo = geo;
    const u = this._u = {uNow: {value: 0}, uSpan: {value: YEAR}, uLZ: {value: LZ}, uCross: {value: 1}, uMix: {value: new T.Vector3(1, 0, 0)}, uMin: {value: 3},
      uShow: {value: new T.Vector3(1, 1, 0)}, uPR: {value: 1}, uUI: {value: 1}, uScale: {value: 1}, uRef: {value: 3}, uRegW: {value: 0}, uDense: {value: 1}};
    // The glowing layer (tier colours on a dark sky): each pixel keeps its brightest star (MAX), as on the site.
    this._glow = new T.ShaderMaterial({uniforms: u, transparent: true, depthTest: false, depthWrite: false, vertexShader: VERTEX,
      blending: T.CustomBlending, blendEquation: T.MaxEquation, blendSrc: T.OneFactor, blendDst: T.OneFactor, premultipliedAlpha: true,
      fragmentShader: `varying vec3 vColor; varying float vAlpha, vSize; uniform float uUI;
        void main() { ${STAR} vec3 c = mix(vColor, vec3(1.0), core * 0.3); float al = min(a, 1.0); gl_FragColor = vec4(c * al, al); }`});
    // The laid-over layer (region colours, and every star on a light page): nearer stars over farther ones.
    this._over = new T.ShaderMaterial({uniforms: u, transparent: true, depthTest: false, depthWrite: false, vertexShader: VERTEX,
      blending: T.CustomBlending, blendEquation: T.AddEquation, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor, premultipliedAlpha: true,
      fragmentShader: `varying vec3 vColor; varying float vAlpha, vSize; uniform float uUI, uDense, uLight;
        void main() { ${STAR}
          float o = pow(min(1.0, a), 1.2) * mix(0.7 * uDense, 0.9, uLight);
          vec3 c = mix(vColor, vec3(1.0), core * core * 0.35 * (1.0 - uLight));
          gl_FragColor = vec4(c * o, o); }`});
    this._over.uniforms = {...u, uLight: {value: 0}};
    this._points = new T.Points(geo, this._glow); this._points.frustumCulled = false; this._scene.add(this._points);
    this._applyState(true);
    this._ro = new ResizeObserver(() => this._resize()); this._ro.observe(this);
    this._io = new IntersectionObserver(es => { this._visible = es.some(e => e.isIntersecting); if (this._visible) this._kick(); }); this._io.observe(this);
    this._interaction();
    this._resize();
  }

  // ---- state from the attributes ----
  _applyState(first) {
    const D = this._D, u = this._u, a = (n, f) => this._a(n, f);
    const endOfYear = y => (Date.UTC(y + 1, 0, 1) - this._x.EPOCH) / MS - 1;
    const years = a('years', 'all').trim(), m = /^(\d{4})(?:\s*[-–]\s*(\d{4}))?$/.exec(years);
    const y0 = new Date(this._x.EPOCH).getUTCFullYear(), y1 = new Date(this._x.EPOCH + this._maxDay * MS).getUTCFullYear();
    let now = this._maxDay, span = (y1 - y0 + 1) * YEAR;
    if (m) { const lo = Math.max(y0, +m[1]), hi = Math.min(y1, +(m[2] || m[1])); now = endOfYear(hi); span = (hi - lo + 1) * YEAR; }
    const nowAttr = a('now', ''); if (/^\d{4}-\d{2}-\d{2}$/.test(nowAttr)) now = (Date.parse(nowAttr + 'T00:00:00Z') - this._x.EPOCH) / MS;
    const lb = Number(a('lookback', 0)); if (lb > 0) span = lb * YEAR;
    this._now = Math.min(this._maxDay, Math.max(0, now)); this._span = Math.min(60 * YEAR, Math.max(60, span));
    this._view = MIX[a('view', 'place')] ? a('view', 'place') : 'place';
    if (this._view === 'topic' && !(D.topics || []).length) this._view = 'place';   // no topics in this pack: no ring of topics to draw
    this._angle = ANGLES[a('angle', 'front')] ? a('angle', 'front') : 'front';
    this._theme = THEMES[a('theme', 'dark')] ? a('theme', 'dark') : 'dark';
    this._colour = (a('colour', a('color', 'tier')) === 'region') ? 'region' : 'tier';
    this._labels = a('labels', 'on') !== 'off';
    this._drift = a('drift', 'off') === 'on' && !matchMedia('(prefers-reduced-motion: reduce)').matches;
    const th = THEMES[this._theme], light = this._theme === 'light';
    this.style.setProperty('--night-sky-bg', a('background', 'solid') === 'transparent' ? 'transparent' : th.bg);
    // colours of every star: its tier, and its region
    const col = this._geo.attributes.aColor.array, reg = this._geo.attributes.aRegC.array;
    const rc = (D.regions || []).map(r => r[th.region] ? rgb(r[th.region]) : null), cr = rgb(th.reviewed), cm = rgb(th.matched), cl = rgb(th.long);
    for (let i = 0; i < this._N; i++) {
      const c = D.kind[i] ? cr : D.long[i] ? cl : cm, r = (D.reg && rc[D.reg[i]]) || c;
      col.set(c, i * 3); reg.set(r, i * 3);
    }
    this._geo.attributes.aColor.needsUpdate = true; this._geo.attributes.aRegC.needsUpdate = true;
    u.uNow.value = this._now; u.uSpan.value = this._span; u.uMin.value = Math.max(2, Number(a('min', 3)) || 3);
    const all = a('evidence', 'all') !== 'reviewed', long = a('long', 'off') === 'on';
    u.uShow.value.set(1, +all, +(all && long));
    u.uRegW.value = this._colour === 'region' ? 1 : 0;
    this._points.material = (light || this._colour === 'region') ? this._over : this._glow;
    this._over.uniforms.uLight.value = light ? 1 : 0;
    u.uScale.value = (1 + .25 * Math.log2(Math.max(1, 41 * YEAR / this._span))) * STAR_BASE * (Number(a('size', 100)) || 100) / 100;
    this._mixTarget = MIX[this._view];
    if (first || !this.isConnected) this._mix = [...this._mixTarget];
    // how crowded the view is: the laid-over layer grows more translucent as more stars crowd it (the site's rule)
    let n = 0; const from = this._now - this._span;
    for (let i = 0; i < this._N; i++) if (D.first[i] > from && D.first[i] <= this._now && D.papers[i] >= u.uMin.value && (D.kind[i] || (all && (!D.long[i] || long)))) n++;
    this._inView = n;
    u.uDense.value = Math.min(1, Math.max(.4, Math.sqrt((this._view === 'place' ? 1500 : 4000) / Math.max(n, 1))));
    this.setAttribute('role', 'img');
    this.setAttribute('aria-label', this.describe());
    this._aim(); this._dirty = true;
  }

  // Draw now, not at the next frame: a film is made frame by frame with a clock its script holds (render.mjs --frames).
  redraw() { if (this._renderer) { this._mix = [...this._mixTarget]; this._draw(); } }

  describe() {
    const D = this._D, t = D.tiers || {}, fmt = d => new Date(this._x.EPOCH + d * MS).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
    return `${D.title || 'Night Sky'}: ${this._inView.toLocaleString('en-US')} stories, each a star, from ${fmt(Math.max(0, this._now - this._span))} to ${fmt(this._now)}, `
      + `arranged by ${{place: 'the place first printed', topic: 'topic', orbit: 'time of year'}[this._view]}; further away is earlier. `
      + (this._colour === 'region' ? 'Coloured by region. ' : `Warm: ${(t.reviewed || {}).label || 'reviewed'}; grey: ${(t.matched || {}).label || 'matched'}. `)
      + ((D.credit || {}).line || '');
  }

  // ---- size and camera ----
  _resize() {
    const w = this.clientWidth, h = this.clientHeight; if (!w || !h || !this._renderer) return;
    const pr = Number(this._a('pixel-ratio', 0)) || Math.min(2, devicePixelRatio || 1);
    // the unit of type and stars follows the element's own box (the kit's rule for figures), not the window
    this._r = Math.max(10, Math.min(28, Math.min(5 + .009 * w, 6 + .016 * h)));
    this._ui = Math.max(.6, Math.min(1.6, this._r / 17));   // stars
    this._tu = Math.max(.85, this._ui);                     // words: never under about 9 px, so a small sky keeps its key and credit legible
    this._W = w; this._H = h; this._pr = pr;
    this._renderer.setPixelRatio(pr); this._renderer.setSize(w, h, false);
    this._camera.aspect = w / h; this._u.uPR.value = pr * this._ui; this._u.uUI.value = this._ui; this._u.uCross.value = Math.min(1, w / h);
    this._ov.width = Math.round(w * pr); this._ov.height = Math.round(h * pr);
    this._aim(); this._dirty = true; this._kick();
  }
  _setCamera(yaw, pitch, dist, tx, ty, tz) {
    const c = this._camera;
    c.position.set(tx + dist * Math.sin(yaw) * Math.cos(pitch), ty + dist * Math.sin(pitch), tz + dist * Math.cos(yaw) * Math.cos(pitch));
    c.up.set(0, 1, 0); c.lookAt(tx, ty, tz); c.updateMatrixWorld(); c.updateProjectionMatrix();
    this._VP = new this._T.Matrix4().multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
  }
  _ndc(x, y, z) { const e = this._VP.elements, w = e[3] * x + e[7] * y + e[11] * z + e[15]; return [(e[0] * x + e[4] * y + e[8] * z + e[12]) / w, (e[1] * x + e[5] * y + e[9] * z + e[13]) / w, w]; }
  _project(x, y, z) { const p = this._ndc(x, y, z); return [(p[0] * .5 + .5) * this._W, (1 - (p[1] * .5 + .5)) * this._H, p[2]]; }
  _fitDistance(yaw, pitch) {
    const c = this._u.uCross.value * 1.18, box = [];
    for (const x of [-c, c]) for (const y of [-c, c]) for (const z of [0, -LZ]) box.push([x, y, z]);
    let lo = 1, hi = 60;
    for (let k = 0; k < 28; k++) {
      const mid = (lo + hi) / 2; this._setCamera(yaw, pitch, mid, 0, 0, -LZ * .42);
      const ok = box.every(([x, y, z]) => { const p = this._ndc(x, y, z); return p[2] > 0 && Math.abs(p[0]) <= .9 && Math.abs(p[1]) <= .88; });
      if (ok) hi = mid; else lo = mid;
    }
    return hi;
  }
  _aim() {
    if (!this._W) return;
    const [yaw, pitch] = ANGLES[this._angle]; this._fit = this._fitDistance(yaw, pitch); this._u.uRef.value = this._fit - LZ * .42;
    if (!this._userCam) Object.assign(this._cam, {yaw, pitch, dist: this._fit, tx: 0, ty: 0, tz: -LZ * .42});
    this._applyCamera();
  }
  _applyCamera() { const c = this._cam; this._setCamera(c.yaw, c.pitch, c.dist, c.tx, c.ty, c.tz); }

  // ---- drawing ----
  _kick() { if (!this._raf && this._renderer && this._visible) this._raf = requestAnimationFrame(t => this._frame(t)); }
  _frame(t) {
    this._raf = 0;
    const dt = this._last ? Math.min(.1, (t - this._last) / 1000) : 0; this._last = t;
    let moving = false;
    for (let k = 0; k < 3; k++) {
      const d = this._mixTarget[k] - this._mix[k];
      if (Math.abs(d) > .0005) { this._mix[k] += d * Math.min(1, dt * 2.4); moving = true; } else this._mix[k] = this._mixTarget[k];
    }
    if (this._drift && this._span < this._maxDay) {
      this._now += this._span * .012 * dt; if (this._now >= this._maxDay) this._now = Math.min(this._maxDay, this._span);
      this._u.uNow.value = this._now; moving = true;
    }
    if (moving || this._dirty) this._draw();
    if (moving || this._dragging) this._kick();
  }
  _draw() {
    this._dirty = false;
    this._u.uMix.value.set(...this._mix); this._applyCamera();
    this._renderer.render(this._scene, this._camera);
    this._overlay();
    if (this.dataset.ready !== '1') { this.dataset.ready = '1'; this._readyResolve(true); this.dispatchEvent(new CustomEvent('nightsky-ready', {bubbles: true})); }
  }
  _fade(age) { const s = this._span; return Math.max(0, Math.min(1, age / (s * .012))) * (1 - Math.max(0, Math.min(1, (age - s * .8) / (s * .2)))); }
  _overlay() {
    const g = this._ov.getContext('2d'), W = this._W, H = this._H, pr = this._pr, th = THEMES[this._theme], ui = this._tu, D = this._D;
    g.setTransform(pr, 0, 0, pr, 0, 0); g.clearRect(0, 0, W, H);
    const c = this._u.uCross.value, mix = this._mix, sq = mix[0], ring = mix[1] + mix[2], fs = px => `${(px * ui).toFixed(2)}px system-ui, -apple-system, "Segoe UI", sans-serif`;
    const zOf = d => -(this._now - d) / this._span * LZ, P = (x, y, z) => this._project(x, y, z), ahead = p => p[2] > .05;
    const line = (pts, color, width = 1) => { g.strokeStyle = color; g.lineWidth = width * ui; g.beginPath(); let pen = false;
      for (const p of pts) { if (!ahead(p)) { pen = false; continue; } pen ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]); pen = true; } g.stroke(); };
    const circle = (r, z, n = 72) => { const pts = []; for (let k = 0; k <= n; k++) { const t = k / n * TAU; pts.push(P(r * Math.sin(t), r * Math.cos(t), z)); } return pts; };
    const rect = (h, z) => [[-h, -h], [h, -h], [h, h], [-h, h], [-h, -h]].map(([x, y]) => P(x, y, z));
    const fitText = (s, x, y, align) => { const tw = g.measureText(s).width, left = align === 'right' ? x - tw : align === 'center' ? x - tw / 2 : x; g.textAlign = 'left'; g.fillText(s, Math.max(6, Math.min(W - 6 - tw, left)), y); };
    g.textBaseline = 'middle';
    if (this._labels) {
      // frames for earlier times, fading with distance, with their year
      const yr = this._span / YEAR, step = yr <= 1.6 ? 'quarter' : yr <= 6 ? 1 : yr <= 15 ? 2 : 5, from = this._now - this._span;
      const y0 = new Date(this._x.EPOCH + Math.max(0, from) * MS).getUTCFullYear(), yEnd = new Date(this._x.EPOCH + this._now * MS).getUTCFullYear();
      g.font = fs(11);
      for (let y = y0; y <= yEnd + 1; y++) for (let mo = 0; mo < 12; mo += 3) {
        if (step !== 'quarter' && (mo || y % step)) continue;
        const d = (Date.UTC(y, mo, 1) - this._x.EPOCH) / MS; if (d > this._now || d < from) continue;
        const z = zOf(d), al = this._fade(this._now - d) * .55; if (al < .03) continue;
        g.globalAlpha = al;
        if (sq > .02) line(rect(c * .98, z), rgba(th.frame, sq));
        if (ring > .02) line(circle(c * .93, z, 48), rgba(th.frame, ring));
        const corner = P(-c * .98 * sq + -c * .66 * ring, c * .98 * sq + c * .66 * ring, z);
        if (ahead(corner)) { g.fillStyle = th.ink2; g.textAlign = 'left'; g.fillText(step === 'quarter' ? MONTHS[mo] + ' ' + y : String(y), corner[0] + 4 * ui, corner[1] - 8 * ui); }
      }
      g.globalAlpha = 1;
      if (sq > .02) line(rect(c * .98, 0), rgba(th.now, .45 * sq), 1.2);
      if (mix[2] > .02) line(circle(c * .93, 0), rgba(th.now, .45 * mix[2]), 1.2);
      const fmt = d => new Date(this._x.EPOCH + d * MS).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
      g.font = '600 ' + fs(12.5); g.fillStyle = th.nowInk; g.textAlign = 'left'; g.fillText('Now · ' + fmt(this._now), 12 * ui, 16 * ui);
      g.font = fs(11); g.fillStyle = th.ink2;
      ['further away = earlier', ...READ((D.nouns || {}).sources || 'newspapers')[this._view]].forEach((s, k) => g.fillText(s, 12 * ui, (32 + 15 * k) * ui));
      if (sq > .02) {   // the towns, on the "now" frame
        g.globalAlpha = sq; const placed = [];
        for (const t of [...D.towns].sort((a, b) => b.stories - a.stories)) {
          const [mx, my] = this._x.mapXY(t.lat, t.lon), p = P(mx * c, my * c, 0); if (!ahead(p)) continue;
          g.fillStyle = th.town; g.beginPath(); g.arc(p[0], p[1], 1.6 * ui, 0, TAU); g.fill();
          if (placed.some(q => Math.abs(q[0] - p[0]) < 70 * ui && Math.abs(q[1] - p[1]) < 13 * ui)) continue;
          placed.push(p); g.fillStyle = th.ink2; fitText(t.name, p[0] + 5 * ui, p[1], 'left');
        }
        g.globalAlpha = 1;
      }
      if (mix[1] > .02 && ahead(P(0, 0, 0))) this._topicRing(g, c, mix[1], th, fs, P, line, fitText);
      if (mix[2] > .02) {   // the months around the ring, and the track of time (one turn a year) receding
        g.globalAlpha = mix[2]; g.font = fs(11);
        for (let mo = 0; mo < 12; mo++) { const t = (mo + .5) / 12 * TAU, p = P(c * Math.sin(t), c * Math.cos(t), 0); if (ahead(p)) { g.fillStyle = th.month; fitText(MONTHS[mo], p[0], p[1], 'center'); } }
        const turns = this._span / YEAR;
        if (turns <= 12) {
          const pts = [], steps = Math.round(turns * 90) + 60;
          for (let k = 0; k <= steps; k++) {
            const d = this._now - this._span * k / steps, dt = new Date(this._x.EPOCH + d * MS), y = dt.getUTCFullYear(), j = Date.UTC(y, 0, 1);
            const t = (dt - j) / (Date.UTC(y + 1, 0, 1) - j) * TAU; pts.push(P(c * .93 * Math.sin(t), c * .93 * Math.cos(t), zOf(d)));
          }
          g.globalAlpha = mix[2] * .5 * Math.min(1, 4 / turns); line(pts, th.track);
        }
        g.globalAlpha = 1;
      }
    }
    this._footer(g, th, ui, W, H, fs);   // ui here is the words' scale
  }
  // The tiers' key (or the regions') and the credit, at the foot of the sky: always drawn, so a sky that travels carries them.
  _footer(g, th, ui, W, H, fs) {
    const D = this._D, t = D.tiers || {}, size = 10.5 * ui, y = H - 10 * ui;
    g.font = fs(10.5); g.textBaseline = 'middle'; g.globalAlpha = 1;
    const keys = this._colour === 'region'
      ? (D.regions || []).filter(r => r[THEMES[this._theme].region]).map(r => [r[THEMES[this._theme].region], r.label])
      : [[th.reviewed, (t.reviewed || {}).label || 'reviewed'], ...(this._u.uShow.value.y ? [[th.matched, (t.matched || {}).label || 'matched']] : [])];
    const credit = [(D.credit || {}).line, D.engine_credit].filter(Boolean).join(' · '), cw = g.measureText(credit).width;
    let x = 12 * ui; const room = W - cw - 36 * ui;
    for (const [colr, label] of keys) {
      const w = size * 1.3 + g.measureText(label).width;
      if (x + w > room && x > 12 * ui) break;
      g.fillStyle = colr; g.beginPath(); g.arc(x + size * .35, y, size * .32, 0, TAU); g.fill();
      g.fillStyle = th.ink2; g.textAlign = 'left'; g.fillText(label, x + size * .95, y); x += w + size * 1.2;
    }
    g.fillStyle = th.ink2; g.textAlign = 'right';
    if (cw < W - 24 * ui) g.fillText(credit, W - 12 * ui, y);
    else { g.font = fs(9); g.fillText(credit, W - 8 * ui, y - 13 * ui); }
  }
  _topicRing(g, c, a, th, fs, P, line, fitText) {
    const D = this._D, X = this._x, ringPt = (r, t, z = 0) => P(r * Math.sin(t), r * Math.cos(t), z), W = this._W, ui = this._tu, narrow = W < 760 * ui;
    const arcPts = (r, a0, a1, z = 0, n = 32) => { const pts = []; for (let k = 0; k <= n; k++) pts.push(ringPt(r, a0 + (a1 - a0) * k / n, z)); return pts; };
    const ctr = ringPt(0, 0), outward = (p) => { const dx = p[0] - ctr[0], d = Math.hypot(dx, p[1] - ctr[1]) || 1; return dx / d > .08 ? 'left' : dx / d < -.08 ? 'right' : 'center'; };
    const arcText = (s, r, a0, a1, font, spacing) => {
      g.font = font; let Q = arcPts(r, a0, a1, 0, 40); const m = Q.length >> 1, dx = Q[m + 1][0] - Q[m - 1][0], dy = Q[m + 1][1] - Q[m - 1][1];
      if (dx < 0 && Math.abs(dx) > Math.abs(dy) * .2) Q = Q.reverse();
      const len = [0]; for (let k = 1; k < Q.length; k++) len.push(len[k - 1] + Math.hypot(Q[k][0] - Q[k - 1][0], Q[k][1] - Q[k - 1][1]));
      const chars = [...s], wid = chars.map(ch => g.measureText(ch).width), tw = wid.reduce((p, q) => p + q, 0) + spacing * (chars.length - 1), total = len[len.length - 1];
      if (tw > total * .94) return false;
      let at = (total - tw) / 2, k = 0; g.textAlign = 'center';
      chars.forEach((ch, j) => {
        const mid = at + wid[j] / 2; while (k < Q.length - 2 && len[k + 1] < mid) k++;
        const f = (mid - len[k]) / Math.max(1e-6, len[k + 1] - len[k]), x = Q[k][0] + (Q[k + 1][0] - Q[k][0]) * f, y = Q[k][1] + (Q[k + 1][1] - Q[k][1]) * f;
        g.save(); g.translate(x, y); g.rotate(Math.atan2(Q[k + 1][1] - Q[k][1], Q[k + 1][0] - Q[k][0])); g.fillText(ch, 0, 0); g.restore();
        at += wid[j] + spacing;
      });
      g.textAlign = 'left'; return true;
    };
    const span = (t1, t2) => { const p = ringPt(c, t1), q = ringPt(c, t2); return Math.hypot(p[0] - q[0], p[1] - q[1]); };
    const sparse = narrow || Math.min(span(0, Math.PI), span(Math.PI / 2, -Math.PI / 2)) / Math.max(1, span(0, Math.PI), span(Math.PI / 2, -Math.PI / 2)) < .8;
    X.famSpan.forEach(sp => {
      if (!sp) return;
      g.globalAlpha = a * .5; line(arcPts(c * .93, sp[0], sp[1]), rgba(th.ring, 1), 1.4);
      g.globalAlpha = a * .45; for (const k of sp[2].slice(1)) line([ringPt(c * .93, X.wedgeA0(k)), ringPt(c * .958, X.wedgeA0(k))], rgba(th.ring, 1));
    });
    g.globalAlpha = a; g.fillStyle = th.ringInk;
    X.famSpan.forEach((sp, j) => {
      if (!sp || (!sparse && sp[2].length === 1)) return;
      const f = D.families[j], names = narrow ? [f.tiny || f.short] : [f.short, f.tiny];
      for (const nm of names) if (nm && arcText(nm.toUpperCase(), c * .972, sp[0], sp[1], '600 ' + fs(narrow ? 9 : 9.5), 1.3 * ui)) return;
      const t = (sp[0] + sp[1]) / 2, p = ringPt(c * 1.05, t); g.font = '600 ' + fs(9); fitText((f.tiny || f.short).toUpperCase(), p[0], p[1], outward(p));
    });
    if (sparse) { g.globalAlpha = 1; return; }
    const L = D.topics.length, text = k => D.topics[k].label + (D.topics[k].provisional ? ' ?' : ''), font = k => (D.topics[k].provisional ? 'italic ' : '') + fs(11);
    const at = (k, step) => { const p = ringPt(c * (1.05 + .055 * step), X.wedgeMid(k)), al = outward(p), tw = g.measureText(text(k)).width;
      return [Math.max(6, Math.min(W - 6 - tw, al === 'right' ? p[0] - tw : al === 'center' ? p[0] - tw / 2 : p[0])), p[1], tw]; };
    const placed = [];
    for (let k = 0; k < L; k++) {
      g.font = font(k);
      for (let step = 0; step < 4; step++) {
        const [x, y, tw] = at(k, step), b = [x, y - 7 * ui, x + tw, y + 7 * ui];
        if (!placed.some(q => q[0] < b[2] + 6 && b[0] < q[2] + 6 && q[1] < b[3] && b[1] < q[3])) {
          placed.push(b); g.fillStyle = D.topics[k].provisional ? th.topicProv : th.ink2; g.textAlign = 'left'; g.fillText(text(k), x, y); break;
        }
      }
    }
    g.globalAlpha = 1;
  }

  // ---- a hand on the sky: drag turns it, Ctrl or a pinch zooms, a double click sets it back ----
  _interaction() {
    if (this._a('interactive', 'on') === 'off') return;
    let last = null;
    this.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY]; this._dragging = true; this.setPointerCapture(e.pointerId); });
    this.addEventListener('pointermove', e => {
      if (!last) return; const dx = e.clientX - last[0], dy = e.clientY - last[1]; last = [e.clientX, e.clientY]; this._userCam = true;
      this._cam.yaw = Math.max(-1.45, Math.min(1.45, this._cam.yaw - dx * .006)); this._cam.pitch = Math.max(-1.2, Math.min(1.2, this._cam.pitch + dy * .006));
      this._dirty = true; this._kick();
    });
    const up = () => { last = null; this._dragging = false; };
    this.addEventListener('pointerup', up); this.addEventListener('pointercancel', up);
    this.addEventListener('wheel', e => {   // the page scrolls; with Ctrl (or a trackpad's pinch) the sky zooms
      if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); this._userCam = true;
      this._cam.dist = Math.min(this._fit * 3, Math.max(this._fit * .08, this._cam.dist * Math.exp(e.deltaY * .002))); this._dirty = true; this._kick();
    }, {passive: false});
    this.addEventListener('dblclick', () => { this._userCam = false; this._aim(); this._dirty = true; this._kick(); });
  }
}
if (!customElements.get('night-sky')) customElements.define('night-sky', NightSky);
export {NightSky};
