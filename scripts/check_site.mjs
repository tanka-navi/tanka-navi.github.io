// 生成したサイトを Playwright で巡回し、公開前に問題がないか確認する。
// 使い方: node scripts/check_site.mjs [--screenshots 出力先]
import { createServer } from "node:http";
import { readFile, stat, mkdir } from "node:fs/promises";
import { extname, join, resolve } from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const ROOT = resolve(new URL("..", import.meta.url).pathname, "site");
const shotDir = process.argv.includes("--screenshots")
  ? process.argv[process.argv.indexOf("--screenshots") + 1]
  : null;
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".xml": "application/xml", ".txt": "text/plain" };

const server = createServer(async (req, res) => {
  let p = join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
  try {
    if ((await stat(p)).isDirectory()) p = join(p, "index.html");
    res.writeHead(200, { "content-type": TYPES[extname(p)] || "application/octet-stream" });
    res.end(await readFile(p));
  } catch {
    res.writeHead(404); res.end("not found");
  }
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const origin = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch();
const problems = [];
const seen = new Set();
const queue = ["/"];
if (shotDir) await mkdir(shotDir, { recursive: true });

for (const vp of [{ name: "pc", width: 1280, height: 900 }, { name: "mobile", width: 375, height: 800 }]) {
  const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height } });
  page.on("console", (m) => m.type() === "error" && !m.text().includes("Failed to load resource") && problems.push(`[${vp.name}] console: ${m.text()}`));
  // 外部画像は CI から読めないことがあるので、表示チェックでは止める
  await page.route(/^https?:\/\/(?!127\.0\.0\.1)/, (r) => r.abort());
  const visit = vp.name === "pc" ? queue : [...seen];
  for (let i = 0; i < visit.length; i++) {
    const path = visit[i];
    if (vp.name === "pc") { if (seen.has(path)) continue; seen.add(path); }
    const resp = await page.goto(origin + path);
    if (!resp || resp.status() !== 200) { problems.push(`${path}: HTTP ${resp?.status()}`); continue; }

    const info = await page.evaluate(() => ({
      title: document.title,
      pr: [".bar .pr-mark", ".site-footer .pr-note"].every((s) => {
        const el = document.querySelector(s);
        return el && el.textContent.includes("広告") && el.getClientRects().length > 0;
      }),
      credit: !!document.querySelector(".credit a[href]"),
      // 構造化データ：壊れていないか、ページの場所が画面の表示と同じか、広告リンクが入っていないか
      ld: [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) => {
        try {
          const d = JSON.parse(s.textContent);
          if (/valuecommerce|afl\.rakuten/.test(s.textContent)) return "広告リンクが入っています";
          if (d["@type"] !== "BreadcrumbList") return "";
          const seen = [...document.querySelectorAll(".crumb > *")].map((x) => x.textContent).join("/");
          return d.itemListElement.map((x) => x.name).join("/") === seen ? "" : "ページの場所が画面の表示と違います";
        } catch { return "形が壊れています"; }
      }).filter(Boolean),
      overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      internal: [...document.querySelectorAll("a[href]")]
        .map((a) => a.getAttribute("href")).filter((h) => !/^(https?:|mailto:|#)/.test(h)),
      external: [...document.querySelectorAll("a[href^='http']")]
        .filter((a) => !a.closest(".credit") && !a.classList.contains("source")) // source は広告ではない公式ページへのリンク
        .map((a) => ({ href: a.href, rel: a.rel })),
    }));
    if (path === "/" || path === "/hayami/") { // 「その値段、安い？」が実際に答えを出すか
      const box = page.locator(".chk");
      await box.locator("[name=price]").fill("1980");
      if (!(await box.locator(".chk-ans").count())) problems.push(`[${vp.name}] ${path}: 「その値段、安い？」の答えが出ません`);
    }
    if (path === "/" && (await page.locator(".flip").count())) { // 値札と単価の見くらべ：切り替えると大きい数字が入れ替わるか
      const width = (s) => page.locator(s).first().evaluate((x) => new DOMMatrix(getComputedStyle(x).transform).a);
      for (const [value, big, small] of [["tag", ".pc-tag", ".pc-unit"], ["unit", ".pc-unit", ".pc-tag"]]) {
        await page.locator(`.flip [value=${value}]`).check();
        await page.waitForTimeout(1600);
        if (!((await width(big)) > (await width(small)))) problems.push(`[${vp.name}] ${path}: 値札と単価の切り替えが動きません`);
      }
    }
    if (path === "/rice/") { // 並べ替え：支払いの少ない順になり、元に戻せるか
      const pays = () => page.locator(".items .item").evaluateAll((x) => x.map((li) => +li.dataset.pay));
      const first = await pays();
      await page.locator(".sort [data-by=pay]").click();
      const low = await pays();
      if (low.some((v, i) => i && v < low[i - 1]) || low.length !== first.length) problems.push(`[${vp.name}] ${path}: 支払いの少ない順になりません`);
      await page.locator(".sort button").first().click();
      if ((await pays()).join() !== first.join()) problems.push(`[${vp.name}] ${path}: 並べ替えが元に戻りません`);
    }
    if (path === "/") { // 目次：広い画面は最初から見え、狭い画面はボタンで開いて閉じられるか
      const toc = page.locator("#toc");
      if (vp.name === "mobile") {
        if (await toc.isVisible()) problems.push(`[mobile] ${path}: 目次が最初から開いています`);
        await page.locator(".toc-open").click();
      }
      if (!(await toc.isVisible())) problems.push(`[${vp.name}] ${path}: 目次が見えません`);
      if (vp.name === "mobile") {
        await toc.getByRole("button").click();
        if (await toc.isVisible()) problems.push(`[mobile] ${path}: 目次が閉じません`);
      }
    }
    for (const x of info.ld) problems.push(`${path}: 構造化データ：${x}`);
    if (!info.title) problems.push(`${path}: title がありません`);
    if (!info.pr) problems.push(`${path}: PR表記（上部の印とフッターの文）がありません`);
    if (!info.credit) problems.push(`${path}: APIのクレジット表記がありません`);
    if (info.overflow) problems.push(`[${vp.name}] ${path}: 横にはみ出しています`);
    for (const x of info.external) {
      // A8.net の広告コードは変更できないので、付いている nofollow のままでよい
      if (/^https:\/\/(policies|tools)\.google\.com\//.test(x.href)) continue;  // プライバシーポリシーの Google の案内（広告ではない）
      if (!x.rel.includes("sponsored") && !(x.href.startsWith("https://px.a8.net/") && x.rel.includes("nofollow"))) problems.push(`${path}: 広告リンクに rel=sponsored がありません: ${x.href}`);
    }
    if (vp.name === "pc") {
      for (const h of info.internal) {
        const next = new URL(h, origin + path).pathname;
        if (!seen.has(next) && !queue.includes(next)) queue.push(next);
      }
    }
    if (shotDir) {
      const file = `${vp.name}${path.replace(/\//g, "_") || "_"}.png`;
      await page.screenshot({ path: join(shotDir, file), fullPage: true });
    }
  }
  await page.close();
}

await browser.close();
server.close();
console.log(`checked ${seen.size} pages`);
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log("OK: 問題は見つかりませんでした");
