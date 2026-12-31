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
const reel = process.argv.includes('--check') ? null : JSON.parse(fs.readFileSync(path.join(dir, 'reel.json'), 'utf8'));
const FPS = 30;
const total = reel && Math.ceil(reel.duration * FPS);
const frames = reel && fs.mkdtempSync(path.join(os.tmpdir(), 'reel-'));
const htmlOf = (r) => 'file://' + fileURLToPath(new URL(`./${['skit.html', 'court.html', 'world/pile.html', 'world/cam.html'].includes(r.template) ? r.template : 'template.html'}`, import.meta.url));

// 各場面で、見えるべき文字が本当に見えているかを確かめる。隠れていたら動画を作らず止める（12/24に別の枠が全場面を覆ったまま投稿したため）
const MUST = {
  ranking: { hook: ['#ht', '#hp', '#hu', '#hask', '#hq'], count: ['#cn'], r3: ['#p3', '#row3 .sz'], r2: ['#p2', '#p3', '#row2 .sz'], r1: ['#p1', '#p2', '#p3', '#row1 .sz'], bar: ['#vm .n', '#vl .n', '#off'], site: ['#stn', '#st .card b', '#st .card span', '#st .go', '#sts'], cta: ['#fw h1', '#fw .ask div', '#fw .end'] },
  quiz: { hook: ['#vn', '#vh h1', '#vtags u', '#vtags .n'], think: ['#oA .n', '#oB .n'], ans: ['#vw', '#vA .n', '#vB .n'], tip: ['#vt .fx', '#ve .n'], site: ['#stn', '#st .card b', '#st .card span', '#st .go', '#sts'], cta: ['#fw h1', '#fw .ask div', '#fw .end'] },
  chart: { hook: ['#cn1', '#ct', '#cv', '#ch .q'], sheet: ['#sn', '#sh h1', '#sb td .n', '#sv'], save: ['#sn', '#sb td .n', '#sv'], site: ['#stn', '#st .card b', '#st .card span', '#st .go', '#sts'], cta: ['#sn', '#sb td .n', '#sv'] },
  pile: { hook: ['#ttl', '#foot'], a: ['#num', '#sub', '#foot'], a2: ['#num', '#foot'], b: ['#num', '#sub', '#foot'], b2: ['#num', '#foot'], cmp: ['#n1', '#n2', '#diff', '#foot'], site: ['#site .box b', '#site .box span', '#site .go', '#ssm'], cta: ['#cta h1', '#cta .ask div', '#csm'] },
  cam: { hook: ['#ttl', '#clk', '#foot'], a: ['#sub', '#foot'], a2: ['#sub', '#foot'], b: ['#sub', '#foot'], b2: ['#sub', '#foot'], end: ['#sub', '#foot'], site: ['#site .box b', '#site .box span', '#site .go', '#ssm'], cta: ['#cta h1', '#cta .ask div', '#csm'] },
  court: { hook: ['#title', '#sub', '#big text'], accuse: ['#sub', '#small text'], object: ['#sub', '#big text'], order: ['#sub'], confess: ['#sub', '#cper', '#cnum'], reply: ['#sub', '#cper', '#cnum'], verdict: ['#sub', '#ban text'], gag: ['#sub', '#cmp .n'], tease: ['#tl', '#tn', '#sub'], site: ['#site .box b', '#site .box span', '#site .go', '#ssm'], cta: ['#cta h1', '#cta .ask div', '#csm'] },
  skit: { hook: ['#title', '#sub', '#small text'], deny: ['#sub'], press: ['#sub'], confess: ['#sub', '#cper', '#cnum'], next: ['#sub', '#big text'], reply: ['#sub', '#cper', '#cnum'], twist: ['#sub'], tease: ['#tl', '#tn', '#sub'], site: ['#site .box b', '#site .box span', '#site .go', '#ssm'], cta: ['#cta h1', '#cta .ask div', '#csm'] },
};
async function verify(page, reel) {
  const must = MUST[reel.format || 'ranking'];
  const bad = [];
  for (const line of reel.lines) {
    if (!must[line.scene]) { bad.push(`${line.scene}: 検査の決まりがない場面`); continue; }
    bad.push(...await page.evaluate(([t, scene, sels]) => {
      render(t);
      const alpha = (el) => { let a = 1; for (; el; el = el.parentElement) { const c = getComputedStyle(el); a *= c.display === 'none' || c.visibility === 'hidden' ? 0 : +c.opacity; } return a; };
      const out = [];
      for (const sel of [...sels, '.pr', ...(R.season ? ['#sea'] : []), ...(R.series && scene === 'hook' ? ['#ser'] : []), ...(R.next && scene === 'cta' ? [R.format === 'chart' ? '#nx2' : '#nx'] : [])]) {
        const els = [...document.querySelectorAll(sel)];
        if (sel === '.pr' && scene === 'site' && getComputedStyle(els[0]).color === 'rgb(255, 255, 255)') out.push(`${scene}: 黄色い画面でPRの文字が白い`);
        if (!els.length) out.push(`${scene}: ${sel} がない`);
        for (const el of els) {
          const b = el.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2;
          const over = document.elementsFromPoint(x, y).find((o) => o.contains(el) || el.contains(o) || (alpha(o) > 0.05 && getComputedStyle(o).backgroundColor !== 'rgba(0, 0, 0, 0)'));
          const cell = el.closest('.row .m'), text = document.createRange(); text.selectNodeContents(el); // 隣の枠に入り込んで切れていないか
          if (cell && text.getBoundingClientRect().right > cell.getBoundingClientRect().right + 1) out.push(`${scene}: ${sel}「${el.textContent}」が隣の枠に隠れている`);
          if (!el.textContent.trim()) out.push(`${scene}: ${sel} が空`);
          else if (alpha(el) < 0.9) out.push(`${scene}: ${sel} が見えない`);
          else if (b.left < 0 || b.right > 1080 || b.top < 0 || b.bottom > 1920) out.push(`${scene}: ${sel} が画面からはみ出している`);
          else if (!over || !(over.contains(el) || el.contains(over))) out.push(`${scene}: ${sel} が #${over?.id || over?.className} に隠れている`);
        }
      }
      // 寸劇: 字幕の枠が、下の日付と声の表記に重なっていないか（12/30に実際に重なった）
      const say = document.querySelector('#say'), foot = document.querySelector('#foot');
      if (say && foot && alpha(say) > 0.5 && say.getBoundingClientRect().bottom > foot.getBoundingClientRect().top) out.push(`${scene}: 字幕が日付と声の表記に重なっている`);
      return out;
    }, [line.voice_end, line.scene, must[line.scene]]));
  }
  if (bad.length) throw new Error(`動画の画面に問題があります\n${bad.join('\n')}`);
  console.log(`reel: ${reel.lines.length}場面の文字が見えることを確認しました`);
}

// 検査だけして終わる。各場面の静止画も残す（全カテゴリの型をまとめて確かめるとき用）
if (process.argv.includes('--check')) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  for (const f of process.argv.slice(2).filter((x) => x.endsWith('.json'))) {
    const r = JSON.parse(fs.readFileSync(f, 'utf8'));
    await page.goto(htmlOf(r));
    await page.evaluate(async (x) => { await document.fonts.load('800 100px Num'); await document.fonts.load('100px Dela', '単'); init(x); await document.fonts.ready; }, r);
    try { await verify(page, r); } catch (e) { console.log(path.basename(f), e.message); process.exitCode = 1; }
    if (process.argv.includes('--shots')) for (const l of r.lines) { await page.evaluate((t) => render(t), l.voice_end); await page.screenshot({ path: f.replace(/\.json$/, `-${l.scene}.jpg`), type: 'jpeg', quality: 80 }); }
  }
  await browser.close();
  process.exit();
}

const world = reel.template?.startsWith('world/'); // 立体の動画は1枚ごとに計算が重い。GPUがなくても描けるようにする
const workers = Math.max(2, os.cpus().length);
let next = 0;
await Promise.all(Array.from({ length: workers }, async (_, n) => {
  const browser = await chromium.launch(world ? { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] } : {});
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.goto(htmlOf(reel));
  await page.evaluate(async (r) => { await document.fonts.load('800 100px Num'); await document.fonts.load('100px Dela', '単'); init(r); await document.fonts.ready; }, reel);
  if (n === 0) await verify(page, reel);
  let page0 = null; // 出だしだけ刑事の場面にする動画（D81）は、2枚目の画面で描く
  if (reel.scene0) {
    page0 = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
    await page0.goto(htmlOf({ template: 'skit.html' }));
    await page0.evaluate(async (r) => { await document.fonts.load('800 100px Num'); await document.fonts.load('100px Dela', '単'); init(r); await document.fonts.ready; }, reel.scene0);
    if (n === 0) await verify(page0, { format: 'skit', lines: reel.scene0.lines.slice(0, 2) });
  }
  while (next < total) {
    const i = next++;
    const p = page0 && i / FPS < reel.lines[1].start - 0.12 ? page0 : page;
    await p.evaluate((t) => render(t), i / FPS);
    await p.screenshot({ path: path.join(frames, `${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 95 });
  }
  await browser.close();
}));
fs.copyFileSync(path.join(frames, '00000.jpg'), path.join(dir, 'cover.jpg'));
const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(frames, '%05d.jpg'),
  '-i', path.join(dir, 'voice.wav'), '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', ...(world ? ['-crf', '22', '-maxrate', '10M', '-bufsize', '10M'] : []),
  // Instagram の処理エラー(2207076)対策: キーフレーム2秒ごと・閉じたGOP・Bフレームなし・編集リストなし・ステレオ
  '-g', String(FPS * 2), '-keyint_min', String(FPS * 2), '-sc_threshold', '0', '-flags', '+cgop', '-bf', '0', '-use_editlist', '0',
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2',
  '-t', String(reel.duration), '-movflags', '+faststart', path.join(dir, 'reel.mp4')], { stdio: 'inherit' });
fs.rmSync(frames, { recursive: true });
if (r.status !== 0) process.exit(1);
console.log(`reel: ${total}コマを動画にしました`);
