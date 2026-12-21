// reel.json と voice.wav から reel.mp4（1080x1920・30fps・H.264/AAC）を作る。使い方: node scripts/reel/render.mjs <フォルダ>
import { createRequire } from 'node:module';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const dir = path.resolve(process.argv[2]);
const reel = JSON.parse(fs.readFileSync(path.join(dir, 'reel.json'), 'utf8'));
const FPS = 30;
const total = Math.ceil(reel.duration * FPS);
const frames = fs.mkdtempSync(path.join(os.tmpdir(), 'reel-'));
const html = 'file://' + fileURLToPath(new URL('./template.html', import.meta.url));

const workers = Math.max(2, os.cpus().length);
let next = 0;
await Promise.all(Array.from({ length: workers }, async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.goto(html);
  await page.evaluate(async (r) => { init(r); await document.fonts.load('800 100px Num'); await document.fonts.ready; }, reel);
  while (next < total) {
    const i = next++;
    await page.evaluate((t) => render(t), i / FPS);
    await page.screenshot({ path: path.join(frames, `${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 95 });
  }
  await browser.close();
}));
fs.copyFileSync(path.join(frames, '00000.jpg'), path.join(dir, 'cover.jpg'));
const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(frames, '%05d.jpg'),
  '-i', path.join(dir, 'voice.wav'), '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
  // Instagram の処理エラー(2207076)対策: キーフレーム2秒ごと・閉じたGOP・Bフレームなし・編集リストなし・ステレオ
  '-g', String(FPS * 2), '-keyint_min', String(FPS * 2), '-sc_threshold', '0', '-flags', '+cgop', '-bf', '0', '-use_editlist', '0',
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2',
  '-t', String(reel.duration), '-movflags', '+faststart', path.join(dir, 'reel.mp4')], { stdio: 'inherit' });
fs.rmSync(frames, { recursive: true });
if (r.status !== 0) process.exit(1);
console.log(`reel: ${total}コマを動画にしました`);
