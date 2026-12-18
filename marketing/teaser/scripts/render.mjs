// Renders the teaser to out/admiro-teaser.mp4.
// 1. vite build  2. Playwright with a fake clock captures 900 frames (30 fps)  3. ffmpeg mixes voice + music bed.
// Usage: npm run render   (needs Playwright with Chromium and ffmpeg on PATH)
//        FRAMES=60 npm run render   renders only the first frames (quick check)
import { execSync, spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { createRequire } from 'node:module';

// Playwright may be installed globally (NODE_PATH) or in this folder.
const { chromium } = createRequire(import.meta.url)('playwright');

const ROOT = resolve(new URL('..', import.meta.url).pathname);
const FPS = 30;
const DURATION = 30;
const TOTAL = Number(process.env.FRAMES || FPS * DURATION);
const OUT = join(ROOT, 'out');
const FRAMES_DIR = join(OUT, 'frames');
// Narration start times (seconds); must match LINES in src/Teaser.jsx.
const VOICE_AT = [0.4, 6.3, 10.5, 17.0, 24.2];

execSync('npx vite build', { cwd: ROOT, stdio: 'inherit' });

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff', '.svg': 'image/svg+xml' };
const dist = join(ROOT, 'dist');
const server = createServer((req, res) => {
  const path = join(dist, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  const file = existsSync(path) && !path.endsWith('/') ? path : join(dist, 'index.html');
  res.writeHead(200, { 'Content-Type': MIME[extname(file)] || 'application/octet-stream' });
  res.end(readFileSync(file));
}).listen(0);
const port = server.address().port;

rmSync(FRAMES_DIR, { recursive: true, force: true });
mkdirSync(FRAMES_DIR, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
// Fake clock, paused: time moves only through runFor, so slow screenshots cannot speed the video up.
await page.clock.install({ time: new Date('2026-01-01T00:00:00Z') });
await page.clock.pauseAt(new Date('2026-01-01T00:00:01Z'));
await page.goto(`http://localhost:${port}/?render=1`);
await page.waitForFunction(() => window.__ready === true, null, { timeout: 30000 });
await page.evaluate(() => window.__start());
await page.clock.runFor(1);

let ms = 0;
for (let f = 0; f < TOTAL; f++) {
  const target = Math.round((f * 1000) / FPS);
  if (target > ms) {
    await page.clock.runFor(target - ms);
    ms = target;
  }
  await page.screenshot({ path: join(FRAMES_DIR, `f${String(f).padStart(4, '0')}.jpg`), type: 'jpeg', quality: 92 });
  if (f % 60 === 0) console.log(`frame ${f}/${TOTAL}`);
}
await browser.close();
server.close();

// Music bed: soft chord pad (A minor -> F -> C -> G), very quiet under the voice.
const chords = [[220, 261.63, 329.63], [174.61, 220, 261.63], [261.63, 329.63, 392], [196, 246.94, 293.66]];
const pad = chords
  .map((c, i) => c.map((hz) => `sin(2*PI*${hz}*t)`).join('+') + `)*between(mod(t,8),${i * 2},${i * 2 + 2})`)
  .map((s) => `(${s}`)
  .join('+');
const pulse = `0.5*sin(2*PI*55*t)*exp(-6*mod(t,0.5))`;
const music = `aevalsrc='0.05*(${pad})+0.06*(${pulse})':s=44100:d=${DURATION}`;

const dur = TOTAL / FPS;
const voiceInputs = VOICE_AT.flatMap((_, i) => ['-i', join(ROOT, 'audio', `line${i + 1}.wav`)]);
const delays = VOICE_AT.map((at, i) => `[${i + 1}:a]aresample=44100,adelay=${Math.round(at * 1000)}|${Math.round(at * 1000)},volume=1.6[v${i}]`).join(';');
const filter = `${delays};[m]lowpass=f=1800,afade=t=in:d=1,afade=t=out:st=${Math.max(0, dur - 2.5)}:d=2.5[bed];` +
  `[bed]${VOICE_AT.map((_, i) => `[v${i}]`).join('')}amix=inputs=${VOICE_AT.length + 1}:normalize=0,alimiter=limit=0.9[a]`;

const args = [
  '-y', '-framerate', String(FPS), '-i', join(FRAMES_DIR, 'f%04d.jpg'),
  ...voiceInputs,
  '-f', 'lavfi', '-i', music.replace(/^aevalsrc=/, 'aevalsrc='),
  '-filter_complex', filter.replace('[m]', `[${VOICE_AT.length + 1}:a]`),
  '-map', '0:v', '-map', '[a]', '-t', String(dur),
  '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p',
  '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
  join(OUT, 'admiro-teaser.mp4'),
];
await new Promise((ok, fail) => {
  const p = spawn('ffmpeg', args, { stdio: ['ignore', 'inherit', 'inherit'] });
  p.on('exit', (code) => (code === 0 ? ok() : fail(new Error(`ffmpeg exited ${code}`))));
});
console.log('done:', join(OUT, 'admiro-teaser.mp4'));
