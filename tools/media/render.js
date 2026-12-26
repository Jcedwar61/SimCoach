// node render.js JOB.json: draws every frame listed in the job with scene.js and pipes them to ffmpeg, or writes stills.
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const job = JSON.parse(fs.readFileSync(process.argv[2])), mods = job.modules, data = job.data;
const page0 = `<!doctype html><style>body{margin:0;background:#000;overflow:hidden}</style><script type="importmap">{"imports":{"three":"/m/three/build/three.module.js","three/addons/":"/m/three/examples/jsm/","@dgreenheck/ez-tree":"/m/@dgreenheck/ez-tree/build/ez-tree.es.js"}}</script><script type="module" src="/scene.js"></script>`;
const type = { '.js': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg' };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/') { r.setHeader('content-type', 'text/html'); return r.end(page0); }
  const f = u.startsWith('/m/') ? path.join(mods, u.slice(3)) : u.startsWith('/data/') ? path.join(data, u.slice(6)) : path.join(__dirname, u);
  fs.readFile(f, (e, b) => { if (e) { r.statusCode = 404; return r.end(); } r.setHeader('content-type', type[path.extname(f)] || 'application/octet-stream'); r.end(b); }); });
(async () => {
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const w = job.width || 1920, h = w * 9 / 16, br = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await br.newPage({ viewport: { width: w, height: h } }); pg.setDefaultTimeout(600000);
  pg.on('console', (m) => { if (m.type() === 'error') console.log('page:', m.text()); }); pg.on('pageerror', (e) => console.log('page error:', e.message));
  await pg.goto(`http://127.0.0.1:${srv.address().port}/?w=${w}`); await pg.waitForFunction('window.ready', null, { polling: 500 });
  if (job.eval) console.log(JSON.stringify(await pg.evaluate(job.eval)));
  const t0 = Date.now(); let n = 0; const parts = job.parts || [job], all = parts.reduce((q, p) => q + p.frames.length, 0);
  for (const part of parts) {
    const ff = part.out && spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(job.fps || 30), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-pix_fmt', 'yuv420p', '-f', 'mp4', part.out + '.part'], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (const f of part.frames) {
      const b = Buffer.from((await pg.evaluate((o) => { window.frame(o); return window.api.renderer.domElement.toDataURL('image/jpeg', 0.95); }, f)).split(',')[1], 'base64');
      if (ff) { if (!ff.stdin.write(b)) await new Promise((r) => ff.stdin.once('drain', r)); } else fs.writeFileSync(f.file, b);
      if (++n % 90 === 0 || n === all) console.log(n, '/', all, ((Date.now() - t0) / n / 1000).toFixed(2), 's a frame');
    }
    if (ff) { ff.stdin.end(); await new Promise((r) => ff.on('close', r)); fs.renameSync(part.out + '.part', part.out); }
  }
  await br.close(); srv.close();
})();
