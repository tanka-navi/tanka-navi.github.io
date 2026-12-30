// アイコンと、リンクを貼ったときに出る画像を作る。デザインを変えたときだけ手元で動かす。使い方: node scripts/brand.mjs
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const root = path.resolve(new URL('..', import.meta.url).pathname);
const font = (f) => `data:font/woff2;base64,${fs.readFileSync(path.join(root, f)).toString('base64')}`;
const head = `<!DOCTYPE html><meta charset="utf-8"><style>
@font-face{font-family:Dela;src:url(${font('scripts/reel/dela-gothic-one-sns.woff2')})}
@font-face{font-family:Num;src:url(${font('static/fonts/barlow-condensed-800-latin.woff2')})}
*{box-sizing:border-box;margin:0}html,body{height:100%}body{background:#ffd91c;color:#17201c;font:700 30px "Noto Sans CJK JP",sans-serif;overflow:hidden;position:relative}
.d{font-family:Dela;font-weight:400;letter-spacing:-.05em;line-height:1.02}.n{font-family:Num;line-height:.9}`;
// サイトのバーコードと同じ考えの線。アイコンでは飾りなので、値段は表さない
const bars = (w, h, xs) => `<svg width="${w}" height="${h}" viewBox="0 0 100 10" preserveAspectRatio="none">${xs.map(([x, t]) => `<rect x="${x}" width="${t}" height="10"/>`).join('')}</svg>`;
const code = [[0, 9], [14, 3], [21, 6], [32, 3], [39, 3], [47, 9], [61, 3], [68, 6], [79, 3], [86, 3], [93, 7]];
const card = (price, unit, win) => `<div class="c"><small>値札</small><p class="n">${price}<i>円</i></p><small>1kgあたり</small><p class="n b">${unit}<i>円</i></p>${win ? '<b class="d w">安い</b>' : ''}</div>`;

const pages = {
  'static/icon.png': [180, 180, `body{display:grid;justify-items:center;align-content:center;gap:9px}.d{font-size:122px;letter-spacing:0;line-height:1}svg{fill:#0b4433}</style><div class="d">安</div>${bars(126, 24, [[0, 16], [26, 8], [44, 16], [70, 8], [86, 14]])}`],
  'docs/brand/instagram-icon.png': [1080, 1080, `body{display:grid;justify-items:center;align-content:center;gap:34px}.d{font-size:290px;line-height:1.06}.k{background:#0b4433;color:#ffd91c;padding:4px 40px 30px;transform:rotate(-4deg)}</style><div class="d">最安</div><div class="d k">挑戦</div>`],
  'static/og.png': [1200, 630, `body{padding:64px 0 0 64px}h1{font-size:132px;line-height:1.14}.k{display:inline-block;font-weight:400;background:#0b4433;color:#ffd91c;padding:0 16px 10px;margin-left:18px;transform:rotate(-4deg)}p.t{margin-top:26px;font-size:31px;line-height:1.55}
.bar{position:absolute;inset:auto 0 0;height:104px;padding:0 64px;background:#0b4433;color:#fff;display:flex;align-items:center;justify-content:space-between}.bar .d{font-size:46px;color:#ffd91c;letter-spacing:-.03em}.bar span{font-size:24px}
.cs{position:absolute;right:56px;top:78px;display:flex;gap:16px}.c{position:relative;width:206px;height:336px;padding:22px 18px;background:#fff}.c small{display:block;font-size:21px;line-height:1.4}.c p{font-size:62px;color:#545e59;margin-bottom:26px}.c p{white-space:nowrap}.c .b{font-size:108px;color:#17201c;margin:4px 0 0}.c i{font:700 22px "Noto Sans CJK JP"}
.w{position:absolute;right:-14px;bottom:16px;background:#d9291c;color:#fff;font-size:30px;padding:9px 16px 11px;transform:rotate(6deg);letter-spacing:0}
.eg{position:absolute;right:56px;top:424px;font-size:20px;font-weight:400}</style>
<h1 class="d">最安<b class="k">挑戦</b><br>レポ</h1><p class="t">送料無料の商品を毎朝集めて、<br>同じ量あたりの値段で、安い順に。</p>
<div class="cs">${card('2,400', '480')}${card('3,800', '380', true)}</div><p class="eg">5kg と 10kg を比べた計算の例です</p>
<div class="bar"><b class="d">今日も、最安に挑戦。</b><span>広告を含みます</span></div>`],
};
const browser = await chromium.launch();
for (const [file, [width, height, css]] of Object.entries(pages)) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.setContent(head + css);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(root, file) });
  await page.close();
}
await browser.close();
