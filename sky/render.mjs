// Photograph a page with headless Chromium (Edge or Chrome) over the DevTools protocol: the night sky as a PNG, with a
// transparent background if asked. Node 18+ (fetch), 22+ (WebSocket); no packages. MIT License, (c) 2026 Haolong.
//
//   node render.mjs --serve DIR [--serve DIR2=/prefix/] --url "render.html?src=..." --width 1600 --height 900
//                   [--scale 2] [--transparent] [--wait "JS expression"] [--timeout 90] --out FILE.png
//   a film:        ... --frames N --frame-js "JS run for frame k of n" --out FOLDER   (frame_00000.png, frame_00001.png, ...)
//
// A small web server on 127.0.0.1 serves the folders for the run only. The browser gets its own temporary profile and
// a debugging port the system chooses (port 0), so it never meets another headless browser on the machine; it is
// closed, and its profile removed, at the end. Prints one line of JSON.
import {spawn} from 'node:child_process';
import {createServer} from 'node:http';
import {existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync, statSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {extname, join, normalize, resolve, sep} from 'node:path';

const args = process.argv.slice(2), opt = (k, d) => { const i = args.lastIndexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const serves = args.flatMap((a, i) => a === '--serve' ? [args[i + 1]] : []).map(s => { const [dir, prefix = '/'] = s.split('='); return [resolve(dir), prefix.endsWith('/') ? prefix : prefix + '/']; });
const W = Number(opt('width', 1600)), H = Number(opt('height', 900)), SCALE = Number(opt('scale', 1)), OUT = opt('out'), TRANSPARENT = args.includes('--transparent');
const WAIT = opt('wait', "(document.querySelector('night-sky')||{dataset:{}}).dataset.ready"), TIMEOUT = Number(opt('timeout', 90)) * 1000;
if (!OUT || !serves.length) { console.error('usage: node render.mjs --serve DIR --url PATH --out FILE.png'); process.exit(2); }

const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.mp3': 'audio/mpeg'};
const server = createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  for (const [dir, prefix] of [...serves].sort((a, b) => b[1].length - a[1].length)) {
    if (!path.startsWith(prefix)) continue;
    const file = normalize(join(dir, path.slice(prefix.length) || 'index.html'));
    if (!file.startsWith(dir + sep) && file !== dir) break;
    if (existsSync(file) && statSync(file).isFile()) { res.writeHead(200, {'Content-Type': TYPES[extname(file)] || 'application/octet-stream'}); res.end(readFileSync(file)); return; }
  }
  res.writeHead(404); res.end();
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;

function browserPath() {
  const env = process.env.NIGHTSKY_BROWSER; if (env && existsSync(env)) return env;
  const c = ['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Google/Chrome/Application/chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge'];
  const hit = c.find(p => existsSync(p)); if (!hit) throw new Error('no Chromium browser found: set NIGHTSKY_BROWSER'); return hit;
}
const profile = mkdtempSync(join(tmpdir(), 'nightsky-render-'));
const browser = spawn(browserPath(), ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
  '--hide-scrollbars', '--ignore-gpu-blocklist', '--mute-audio', 'about:blank'], {stdio: 'ignore'});
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws, done = false;
async function finish(code, info) {
  if (done) return; done = true;
  try { if (ws) ws.send(JSON.stringify({id: 999999, method: 'Browser.close'})); } catch {}
  await sleep(600); try { browser.kill(); } catch {} server.close();
  for (let k = 0; k < 10; k++) { try { rmSync(profile, {recursive: true, force: true}); break; } catch { await sleep(300); } }
  console.log(JSON.stringify(info)); process.exit(code);
}
setTimeout(() => finish(1, {error: 'timed out'}), TIMEOUT + 20000);
try {
  let port = 0;
  for (let k = 0; k < 100 && !port; k++) { await sleep(150); const f = join(profile, 'DevToolsActivePort'); if (existsSync(f)) port = Number(readFileSync(f, 'utf8').split('\n')[0]); }
  if (!port) throw new Error('the browser did not start');
  let tab;
  for (let k = 0; k < 50 && !tab; k++) { try { tab = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page'); } catch {} if (!tab) await sleep(150); }
  ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0; const waiting = {};
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && waiting[m.id]) { waiting[m.id](m); delete waiting[m.id]; } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; waiting[i] = r; ws.send(JSON.stringify({id: i, method, params})); });
  await send('Emulation.setDeviceMetricsOverride', {width: W, height: H, deviceScaleFactor: SCALE, mobile: false});
  if (TRANSPARENT) await send('Emulation.setDefaultBackgroundColorOverride', {color: {r: 0, g: 0, b: 0, a: 0}});
  await send('Page.enable');
  await send('Page.navigate', {url: base + opt('url', 'render.html').replace(/^\//, '')});
  const t0 = Date.now(); let state = '';
  while (Date.now() - t0 < TIMEOUT) {
    const r = await send('Runtime.evaluate', {expression: `String(${WAIT})`, returnByValue: true});
    state = r.result && r.result.result ? r.result.result.value : '';
    if (state === '1' || state === 'true' || state === 'error') break;
    await sleep(250);
  }
  if (state === 'error' || !(state === '1' || state === 'true')) {
    const why = await send('Runtime.evaluate', {expression: "(document.querySelector('night-sky')?.shadowRoot?.querySelector('p')?.textContent)||''", returnByValue: true});
    throw new Error('the page was not ready: ' + (state || 'no answer') + ' ' + ((why.result && why.result.result && why.result.result.value) || ''));
  }
  await sleep(400);   // two more frames, for anything that eases in
  const FRAMES = Number(opt('frames', 0));
  if (FRAMES > 0) {   // a film: for each frame, the page's own script sets the moment (k of n) and draws it, then the frame is taken
    const js = opt('frame-js', ''), dir = OUT;
    for (let k = 0; k < FRAMES; k++) {
      const r = await send('Runtime.evaluate', {expression: `(async (k, n) => { ${js} })(${k}, ${FRAMES})`, awaitPromise: true});
      if (r.result && r.result.exceptionDetails) throw new Error('frame script: ' + JSON.stringify(r.result.exceptionDetails).slice(0, 300));
      const shot = await send('Page.captureScreenshot', {format: 'png', fromSurface: true, captureBeyondViewport: false});
      writeFileSync(join(dir, `frame_${String(k).padStart(5, '0')}.png`), Buffer.from(shot.result.data, 'base64'));
    }
    await finish(0, {frames: FRAMES, dir, width: Math.round(W * SCALE), height: Math.round(H * SCALE)});
  }
  const shot = await send('Page.captureScreenshot', {format: 'png', fromSurface: true, captureBeyondViewport: false});
  writeFileSync(OUT, Buffer.from(shot.result.data, 'base64'));
  await finish(0, {out: OUT, width: Math.round(W * SCALE), height: Math.round(H * SCALE)});
} catch (e) { await finish(1, {error: String(e && e.message || e)}); }
