// 「値札の裁判」（D88）。質感と光は本物らしく、顔は人形劇のように大きく動かす。商品も人も自作の形で、実在のものに似せない。
import { THREE, stage, tex, yen, $, ease, out, c01, rng } from './common.js';
import { SVGLoader } from 'three/addons/loaders/SVGLoader.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import GLYPH from './glyphs.json';
const V = (x, y, z) => new THREE.Vector3(x, y, z), S = {}, PI = Math.PI;
let R, st, cam, rt, quad, qs, qc, J, A, B, gavel, spot, key, fill, rim, room, n1, n2, nv, dust, conf, tagA, tagB, hug, standA, dock, halo, table, cloth, motes;

const mesh = (geo, m, p, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; p.add(o); return o; };
const phys = (o) => new THREE.MeshPhysicalMaterial(o);

// ---- 質感 ----
const wood = (base, dark, seed) => { const q = rng(seed), t = tex(1024, 1024, (c, w, h) => {
  c.fillStyle = base; c.fillRect(0, 0, w, h);
  for (let i = 0; i < 420; i++) { const x = q() * w, a = q() * 26, f = .4 + q() * 1.4; c.strokeStyle = dark; c.globalAlpha = .05 + q() * .2; c.lineWidth = .6 + q() * 3; c.beginPath(); for (let y = 0; y <= h; y += 32) c.lineTo(x + Math.sin(y / h * PI * 2 * Math.round(1 + f) + i) * a * .4 + Math.sin(y / h * PI * 2) * a, y); c.stroke(); }
  c.globalAlpha = 1; }); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; };
const gray = (n, draw) => { const t = tex(n, n, draw); t.colorSpace = THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; };
// 米粒が袋を内側から押している凹凸
const grains = () => gray(1024, (c, w) => { const q = rng(9); c.fillStyle = '#555'; c.fillRect(0, 0, w, w); for (let i = 0; i < 5200; i++) { c.save(); c.translate(q() * w, q() * w); c.rotate(q() * PI); const g = c.createRadialGradient(0, 0, 0, 0, 0, 13); g.addColorStop(0, '#fff'); g.addColorStop(1, '#4a4a4a'); c.fillStyle = g; c.globalAlpha = .75; c.beginPath(); c.ellipse(0, 0, 14, 6, 0, 0, 7); c.fill(); c.restore(); } });
// クラフト紙のしわと繊維
const paper = () => gray(1024, (c, w) => { const q = rng(4); c.fillStyle = '#808080'; c.fillRect(0, 0, w, w); for (let i = 0; i < 130; i++) { let x = q() * w, y = q() * w, a = q() * 7; const lw = 3 + q() * 14, up = q() < .5; for (let k = 0; k < 7; k++) { const nx = x + Math.cos(a) * 60, ny = y + Math.sin(a) * 60; for (const [d, col] of [[0, up ? '#fff' : '#000'], [lw * .8, up ? '#000' : '#fff']]) { c.strokeStyle = col; c.globalAlpha = .13; c.lineWidth = lw; c.beginPath(); c.moveTo(x + d, y + d); c.lineTo(nx + d, ny + d); c.stroke(); } x = nx; y = ny; a += (q() - .5) * 1.1; } } c.globalAlpha = .1; for (let i = 0; i < 16000; i++) { c.fillStyle = q() < .5 ? '#fff' : '#000'; c.fillRect(q() * w, q() * w, 1 + q() * 9, 1); } });
const kraft = () => tex(1024, 1024, (c, w) => { const q = rng(6); c.fillStyle = '#b98a55'; c.fillRect(0, 0, w, w); for (let i = 0; i < 9000; i++) { c.fillStyle = q() < .5 ? '#e0b988' : '#7d5630'; c.globalAlpha = .16; c.fillRect(q() * w, q() * w, 2 + q() * 14, 1.4); } c.globalAlpha = 1; });

// 中身の詰まった袋。w,d は高さ v(0〜1)での半分の幅と奥行き
function sack(w, d, h, seed, amp, cols) {
  const nu = 160, nv = 130, pos = [], uv = [], idx = [], q = rng(seed), ph = [...Array(12)].map(() => q() * 7);
  for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) {
    const v = j / nv, a = i / nu * PI * 2, e = .62, cx = Math.cos(a), sz = Math.sin(a), W = w(v), D = d(v);
    const top = Math.pow(c01((v - .72) / .2), 1.5) * (1 - c01((v - .95) / .05) * .35), bot = Math.pow(c01((.16 - v) / .16), 2);
    const fold = top * (.13 * Math.sin(a * 11 + ph[0]) + .09 * Math.sin(a * 17 + ph[5]) - .16) + bot * .05 * Math.sin(a * 9 + ph[1]);
    const lump = amp * (Math.sin(a * 3 + v * 7 + ph[2]) * .5 + Math.sin(a * 5 - v * 11 + ph[3]) * .35 + Math.sin(a * 2 + v * 19 + ph[4]) * .3);
    const k = 1 + fold + lump * (1 - top) * (v > .02 ? 1 : 0);
    pos.push(Math.sign(cx) * Math.pow(Math.abs(cx), e) * W * k, v * h, Math.sign(sz) * Math.pow(Math.abs(sz), e) * D * k); uv.push(i / nu * 3, v * 2);
    if (i < nu && j < nv) { const p = j * (nu + 1) + i; idx.push(p, p + nu + 1, p + 1, p + 1, p + nu + 1, p + nu + 2); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals(); if (cols) g.setAttribute('color', new THREE.Float32BufferAttribute([...Array(nv + 1)].flatMap((_, j) => [...Array(nu + 1)].flatMap(() => cols(j / nv))), 3));
  const n = g.attributes.normal; for (let j = 0; j <= nv; j++) { const a = j * (nu + 1), b = a + nu, m = V(n.getX(a) + n.getX(b), n.getY(a) + n.getY(b), n.getZ(a) + n.getZ(b)).normalize(); for (const k of [a, b]) n.setXYZ(k, m.x, m.y, m.z); }
  return g;
}

// ---- 顔。目玉・まぶた・まゆ・口が動く ----
function face(p, y, z, r, dx, lidMat, browMat, o = {}) {
  const f = new THREE.Group(); f.position.set(0, y, z); p.add(f); const eyes = [], brows = [];
  for (const s of [-1, 1]) {
    const e = new THREE.Group(); e.position.set(s * dx, 0, 0); f.add(e);
    mesh(new THREE.SphereGeometry(r, 40, 28), phys({ color: 0xfbf8f0, roughness: .12, clearcoat: 1, clearcoatRoughness: .05 }), e);
    const pu = new THREE.Group(); e.add(pu);
    const iris = mesh(new THREE.SphereGeometry(r * .6, 32, 20), phys({ color: o.iris || 0x2a1509, roughness: .1, clearcoat: 1, clearcoatRoughness: .02 }), pu, 0, 0, r * .56); iris.scale.z = .82;
    const hl = mesh(new THREE.SphereGeometry(r * .15, 14, 10), new THREE.MeshBasicMaterial({ color: 0xffffff }), pu, r * .2, r * .25, r * .98); hl.castShadow = false;
    const lids = [0, 1].map((k) => { const g = new THREE.Group(); e.add(g); const m = mesh(new THREE.SphereGeometry(r * 1.09, 36, 16, 0, PI * 2, 0, PI / 2), lidMat, g); if (k) m.rotation.z = PI; return g; });
    eyes.push({ e, pu, lids, s });
    const b = mesh(new THREE.CapsuleGeometry(r * (o.bt || .2), r * 1.5, 8, 20), browMat, f, s * dx, r * 1.45, r * .75); b.rotation.z = PI / 2; brows.push(b);
  }
  const mg = new THREE.Group(); mg.scale.setScalar(o.ms || 1); mg.position.set(0, -(o.my || 2.1) * r, (o.mz || .35) * r); f.add(mg);
  const mo = mesh(new THREE.SphereGeometry(r * .62, 36, 24), phys({ color: 0x35090a, roughness: .35, clearcoat: .6 }), mg); mo.scale.z = .3; mo.castShadow = false;
  const tg = mesh(new THREE.SphereGeometry(r * .4, 24, 16), phys({ color: 0xd9524c, roughness: .4 }), mg, 0, -r * .28, r * .1); tg.scale.set(1, .5, .32); tg.castShadow = false;
  const lip = mesh(new THREE.TorusGeometry(r * .62, r * .09, 14, 44), lidMat, mg); lip.position.z = r * .03;
  return { f, set({ open = .8, low = .1, tilt = 0, brow = 0, bt = 0, lx = 0, ly = 0, wide = 1, talk = 0, smile = 0, blink = 0, pup = 1 }) {
    eyes.forEach(({ pu, lids, s }) => { const u = open * (1 - blink); lids[0].rotation.set(.35 - 1.25 * u, 0, s * tilt); lids[1].rotation.set(1.5 - 1.15 * (low + blink * .3), 0, s * smile * .2); pu.rotation.set(-ly, lx, 0); pu.scale.set(pup, pup, 1); });
    brows.forEach((b, i) => { const s = i ? 1 : -1; b.position.y = r * (1.45 + brow); b.rotation.z = PI / 2 + s * bt; });
    const h = .1 + talk * .95; mo.scale.set(wide, h, .3); lip.scale.set(wide, h, 1); tg.scale.set(wide, .5 * h, .32); mg.rotation.z = smile * .06;
  } };
}

function letters(str, size, mat, gap = .02) {
  const g = new THREE.Group(), L = new SVGLoader(); let x = 0;
  for (const ch of str) {
    const [u, w, d] = GLYPH[ch], jp = ch > '\u3000', k = size / u * (jp ? (str.length < 3 ? 1 : .52) : 1.38);
    const shapes = L.parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${d}"/></svg>`).paths.flatMap((p) => SVGLoader.createShapes(p));
    const geo = new THREE.ExtrudeGeometry(shapes, { depth: .42 / k, bevelEnabled: true, bevelThickness: .05 / k, bevelSize: .035 / k, bevelOffset: (jp ? -.035 : 0) / k, bevelSegments: 4, curveSegments: 8 }); geo.scale(k, k, k); geo.computeBoundingBox();
    const b = geo.boundingBox; geo.translate(x - b.min.x, ch === ',' ? 0 : -b.min.y, -.2); mesh(geo, mat, g); x += b.max.x - b.min.x + size * (.04 + gap);
  }
  g.children.forEach((c) => c.geometry.translate(-x / 2, 0, 0)); const o = new THREE.Group(); o.add(g); o.userData.w = x; return o;
}

function tag(p, name, s, w, x, y, z) {
  const t = tex(900, 520, (c, W, H) => { c.fillStyle = '#fffdf6'; c.fillRect(0, 0, W, H); c.strokeStyle = '#d9291c'; c.lineWidth = 22; c.strokeRect(22, 22, W - 44, H - 44); c.fillStyle = '#17201c'; c.textAlign = 'center'; c.font = '900 104px "Noto Sans CJK JP"'; c.fillText(`${name}　${s.total}`, W / 2, 158, W - 100); c.font = '800 330px Num'; const n = yen(s.pay), tw = c.measureText(n).width; c.fillStyle = '#d9291c'; c.fillText(n, W / 2 - 52, 448); c.font = '900 110px "Noto Sans CJK JP"'; c.fillText('円', W / 2 + tw / 2 + 14, 444); });
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.x = -.1; p.add(g);
  const side = phys({ color: 0xe9e2cf, roughness: .8 }), m = new THREE.Mesh(new THREE.BoxGeometry(w, w * .578, .05), [side, side, side, side, phys({ map: t, roughness: .55, clearcoat: .25 }), side]); m.castShadow = true; m.receiveShadow = true; g.add(m); return g;
}

window.init = (r) => {
  R = window.R = r; r.lines.forEach((l) => { S[l.scene] = l; });
  st = stage($('gl'), 1080, 1920, { exposure: 1.12, env: .22 }); const { scene } = st; scene.background = new THREE.Color(0x070403); scene.fog = new THREE.Fog(0x0b0604, 18, 46);
  // 法廷
  const wt = wood('#6a3b1f', '#1f0d05', 3), wt2 = wood('#8a5129', '#2a1307', 8); wt.repeat.set(1, 1);
  const w1 = phys({ map: wt, bumpMap: wt, bumpScale: 1.2, roughness: .42, clearcoat: .35, clearcoatRoughness: .35 }), w2 = phys({ map: wt2, bumpMap: wt2, bumpScale: 1, roughness: .34, clearcoat: .6, clearcoatRoughness: .25 }), gold = phys({ color: 0xe0a93a, metalness: 1, roughness: .24 });
  const box = (p, m, x, y, z, w, h, d, ra = .05) => mesh(new RoundedBoxGeometry(w, h, d, 3, ra), m, p, x, y, z);
  room = new THREE.Group(); scene.add(room);
  const fl = mesh(new THREE.PlaneGeometry(60, 60), phys({ map: (() => { const t = wood('#4a2814', '#140803', 12); t.repeat.set(8, 8); return t; })(), roughness: .28, clearcoat: .5, clearcoatRoughness: .2 }), room); fl.rotation.x = -PI / 2;
  for (let i = -6; i <= 6; i++) { box(room, w1, i * 2.6, 7, -11, 2.5, 14, .5); box(room, w2, i * 2.6, 9.4, -10.75, 1.8, 6.6, .3, .08); box(room, w2, i * 2.6, 3, -10.75, 1.8, 4.4, .3, .08); }
  const velvet = phys({ color: 0x6b0f12, roughness: .95, sheen: 1, sheenColor: new THREE.Color(0xff6a5a), sheenRoughness: .45 });
  { const g = new THREE.PlaneGeometry(6.4, 13, 160, 16), a = g.attributes.position; for (let i = 0; i < a.count; i++) a.setZ(i, Math.sin(a.getX(i) * 9) * .16); g.computeVertexNormals(); cloth = mesh(g, velvet, room, 0, 7.4, -10.2); }
  const emblem = new THREE.Group(); emblem.position.set(0, 11.6, -9.9); room.add(emblem); { const t = mesh(new THREE.TorusGeometry(1.05, .1, 16, 60), gold, emblem); mesh(new THREE.CylinderGeometry(.06, .06, 1.3, 12), gold, emblem); const b = mesh(new THREE.CylinderGeometry(.05, .05, 1.3, 12), gold, emblem, 0, .45, 0); b.rotation.z = PI / 2; for (const s of [-1, 1]) { const c = mesh(new THREE.SphereGeometry(.28, 24, 12, 0, PI * 2, PI / 2, PI / 2), gold, emblem, s * .58, 0, 0); c.scale.y = .6; } void t; }
  // 裁判長の席
  box(room, w2, 0, 5.05, -5.9, 7.4, .32, 2.5, .1); box(room, w1, 0, 2.45, -5.9, 6.8, 4.9, 2.1); for (const x of [-2.2, 0, 2.2]) { box(room, w2, x, 2.5, -4.82, 1.85, 3.7, .16, .06); } box(room, gold, 0, 4.72, -4.82, 6.8, .09, .12, .03);
  // 被告席・証人席
  const stand = (w, h, name) => { const g = new THREE.Group(); scene.add(g); box(g, w2, 0, h, 0, w, .26, 2.5, .08); box(g, w1, 0, h / 2 - .1, 0, w - .3, h - .1, 2.2); box(g, gold, 0, h - .24, 1.13, w - .3, .06, .05, .02);
    const t = tex(700, 200, (c, W, H) => { const q = c.createLinearGradient(0, 0, 0, H); q.addColorStop(0, '#f4d078'); q.addColorStop(1, '#b8812a'); c.fillStyle = q; c.fillRect(0, 0, W, H); c.fillStyle = '#2a1307'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.font = '900 128px "Noto Sans CJK JP"'; c.fillText(name, W / 2, H / 2 + 6); });
    mesh(new THREE.BoxGeometry(1.5, .43, .05), phys({ map: t, metalness: .5, roughness: .32 }), g, 0, h - .58, 1.15); return g; };
  dock = stand(3.6, 1.15, '被告'); standA = stand(2.7, 1.15, '訴えた人');
  // 被告: 大袋（ひもで口をしばった紙袋）
  const km = phys({ map: kraft(), bumpMap: paper(), bumpScale: 3, roughness: .78, sheen: .2 }), felt = phys({ color: 0x2b1a10, roughness: 1, sheen: 1, sheenColor: new THREE.Color(0x8a6a50) });
  B = new THREE.Group(); scene.add(B); const Bi = new THREE.Group(); B.add(Bi); B.userData.i = Bi;
  const pin = (v) => 1 - .62 * Math.exp(-Math.pow((v - .87) / .045, 2));
  mesh(sack((v) => (1.28 + .16 * Math.sin(v * PI)) * pin(v) * (1 - .1 * c01((v - .6) / .3)), (v) => (.7 + .34 * Math.sin(Math.min(1, v * 1.15) * PI)) * (v > .82 ? .62 + .1 * Math.sin(v * 30) : 1) * pin(v), 4.5, 21, .03), km, Bi);
  const rope = phys({ color: 0xe9d9b0, roughness: .9, bumpMap: paper(), bumpScale: 3 }); for (let i = 0; i < 3; i++) { const t = mesh(new THREE.TorusGeometry(.5, .055, 12, 50), rope, Bi, 0, 3.84 + i * .08, 0); t.rotation.x = PI / 2; t.scale.set(1.13, .72, 1); }
  for (const s of [-1, 1]) { const t = mesh(new THREE.TorusGeometry(.24, .05, 10, 30), rope, Bi, s * .25, 3.93, .5); t.rotation.set(.2, 0, s * .4); t.scale.x = 1.25; const e = mesh(new THREE.CapsuleGeometry(.045, .5, 6, 10), rope, Bi, s * .13, 3.6, .55); e.rotation.z = s * .25; }
  B.userData.f = face(Bi, 2.92, .9, .33, .43, phys({ color: 0xa9793f, roughness: .8 }), felt, { my: 1.95 }); tagB = tag(Bi, r.name, r.side.big, 2.15, 0, .92, 1.1);
  // 訴えた人: 小さい袋（米粒の凹凸が浮いた、つやのあるビニール袋）
  const pm = phys({ color: 0xffffff, vertexColors: true, bumpMap: grains(), bumpScale: 5, roughness: .3, clearcoat: .9, clearcoatRoughness: .18, sheen: .3 });
  A = new THREE.Group(); scene.add(A); const Ai = new THREE.Group(); A.add(Ai); A.userData.i = Ai;
  mesh(sack((v) => (.92 + .1 * Math.sin(v * PI)) * (1 - .06 * c01((v - .8) / .2)), (v) => .06 + .56 * Math.pow(Math.sin(c01(v * 1.02) * PI * .94 + .1), .55), 3.1, 33, .025, (v) => (v > .875 || v < .05 ? [.03, .2, .085] : v > .845 && v < .86 ? [.75, .5, .08] : [.8, .74, .58])), pm, Ai);
  A.userData.f = face(Ai, 2.12, .54, .27, .35, phys({ color: 0xe4dfcb, roughness: .4, clearcoat: .5 }), felt, { my: 1.9 }); tagA = tag(Ai, r.name, r.side.small, 1.6, 0, .62, .82);
  A.userData.sw = [-1, 1].map((s) => { const d = mesh(new THREE.SphereGeometry(.09, 20, 14), phys({ color: 0x9fdcff, roughness: .02, transmission: 0, transparent: true, opacity: .8, clearcoat: 1, envMapIntensity: 3 }), Ai, s * .78, 2.4, .5); d.scale.y = 1.4; return d; });
  // 裁判長
  J = new THREE.Group(); J.position.set(0, 5.2, -7.6); scene.add(J); const skin = phys({ color: 0xe0a47c, roughness: .52, sheen: .6, sheenColor: new THREE.Color(0xff8a66), sheenRoughness: .5, clearcoat: .12 }), robe = phys({ color: 0x0c0d10, roughness: .85, sheen: 1, sheenColor: new THREE.Color(0x66708a), sheenRoughness: .4 }), wig = phys({ color: 0xd9d4c6, roughness: .8, sheen: .5 });
  { const g = new THREE.SphereGeometry(1, 60, 40), t = mesh(g, robe, J, 0, .1, 0); t.scale.set(2.15, 2.1, 1.15); for (const s of [-1, 1]) { const a = mesh(new THREE.CapsuleGeometry(.52, 1.5, 10, 24), robe, J, s * 1.85, .1, .35); a.rotation.set(-.6, 0, s * .35); }
    for (const s of [-1, 1]) { const c = mesh(new RoundedBoxGeometry(.42, 1.15, .08, 3, .03), phys({ color: 0xffffff, roughness: .7 }), J, s * .2, 1.28, 1.02); c.rotation.set(-.32, 0, s * .12); } }
  const H = new THREE.Group(); H.position.set(0, 2.15, .35); J.add(H); J.userData.h = H;
  const hd = mesh(new THREE.SphereGeometry(1, 56, 40), skin, H, 0, .85, 0); hd.scale.set(.98, 1.14, .96); const jaw = mesh(new THREE.SphereGeometry(.72, 40, 28), skin, H, 0, .15, .16); jaw.scale.set(1.08, .72, .95);
  for (const s of [-1, 1]) { const e = mesh(new THREE.SphereGeometry(.24, 24, 18), skin, H, s * .97, .72, 0); e.scale.set(.5, 1, .8); const ck = mesh(new THREE.SphereGeometry(.3, 24, 18), skin, H, s * .48, .42, .68); ck.scale.z = .7; }
  const nose = mesh(new THREE.SphereGeometry(.25, 32, 24), phys({ color: 0xdf8d68, roughness: .42, clearcoat: .25 }), H, 0, .62, 1.08); nose.scale.set(1, .92, 1);
  const blush = [-1, 1].map((s) => { const m = mesh(new THREE.CircleGeometry(.24, 30), new THREE.MeshBasicMaterial({ color: 0xff4d4d, transparent: true, opacity: 0, depthWrite: false }), H, s * .56, .46, .96); m.rotation.y = s * .5; m.castShadow = false; return m; }); J.userData.blush = blush;
  // かつら（巻き毛の列）
  { const curl = new THREE.TorusGeometry(.15, .085, 12, 22), ms = [], o = new THREE.Object3D(); const cy = new THREE.CapsuleGeometry(.155, .34, 8, 18);
    for (let j = 0; j < 7; j++) for (let i = -4; i <= 4; i++) { const th = i / 4 * 1.32, ph = .52 + j * .32; o.position.set(Math.sin(th) * Math.sin(ph) * 1.1, .9 + Math.cos(ph - .75) * 1.2 * Math.cos(th * .55), .62 * Math.cos(th) - j * .27); o.rotation.set(0, 0, PI / 2 - th * .7); o.scale.setScalar(1); o.updateMatrix(); ms.push(o.matrix.clone()); }
    for (const s of [-1, 1]) for (let k = 0; k < 6; k++) for (let d = 0; d < 2; d++) { o.position.set(s * (1.1 + (k > 3 ? .05 : 0)), 1.42 - k * .33, .22 - d * .42); o.rotation.set(PI / 2, 0, 0); o.scale.setScalar(1.06); o.updateMatrix(); ms.push(o.matrix.clone()); }
    const im = new THREE.InstancedMesh(cy, wig, ms.length); ms.forEach((m, i) => im.setMatrixAt(i, m)); im.castShadow = im.receiveShadow = true; H.add(im); void curl; }
  const mst = phys({ color: 0xe2ddd0, roughness: .85, sheen: .6 });
  J.userData.f = face(H, .92, .8, .25, .38, skin, mst, { my: 3.2, mz: .72, bt: .34, ms: 1.75 }); for (const s of [-1, 1]) for (let k = 0; k < 5; k++) { const m = mesh(new THREE.CapsuleGeometry(.09 - k * .008, .24, 8, 14), mst, H, s * (.1 + k * .11), .40 - k * k * .012, 1.03 - k * .055); m.rotation.set(.1, 0, s * (.75 + k * .12)); }
  for (const s of [-1, 1]) { mesh(new THREE.TorusGeometry(.33, .032, 14, 48), gold, H, s * .39, .9, 1.13); const g = mesh(new THREE.CircleGeometry(.32, 40), phys({ color: 0xffffff, transparent: true, opacity: .05, roughness: .02, envMapIntensity: 1.5, depthWrite: false }), H, s * .39, .9, 1.13); g.castShadow = false; } { const b = mesh(new THREE.CapsuleGeometry(.028, .1, 6, 10), gold, H, 0, .94, 1.16); b.rotation.z = PI / 2; }
  // 木づちと手
  gavel = new THREE.Group(); gavel.position.set(2.0, 5.5, -5.1); scene.add(gavel);
  { const g = new THREE.Group(); gavel.add(g); gavel.userData.g = g; const h = mesh(new THREE.CylinderGeometry(.075, .1, 2.0, 20), w2, g, -.95, 0, 0); h.rotation.z = PI / 2; const P = [[0, -.62], [.4, -.62], [.43, -.56], [.43, -.44], [.37, -.4], [.37, .4], [.43, .44], [.43, .56], [.4, .62], [0, .62]].map(([x, y]) => new THREE.Vector2(x, y)); mesh(new THREE.LatheGeometry(P, 40), w2, g); for (const y of [-.42, .42]) { const t = mesh(new THREE.TorusGeometry(.375, .035, 10, 40), gold, g, 0, y, 0); t.rotation.x = PI / 2; }
    const hand = new THREE.Group(); hand.position.set(-1.75, 0, 0); g.add(hand); mesh(new THREE.SphereGeometry(.3, 26, 18), skin, hand).scale.set(1, .85, 1.05); for (let i = 0; i < 4; i++) { const f = mesh(new THREE.CapsuleGeometry(.095, .2, 8, 14), skin, hand, -.22 + i * .15, -.04, .24); f.rotation.x = .3; } const sl = mesh(new THREE.CylinderGeometry(.34, .5, .8, 28), robe, hand, -.55, -.08, -.1); sl.rotation.z = PI / 2 - .1; }
  mesh(new THREE.CylinderGeometry(.62, .68, .16, 40), w2, scene, 2.0, 5.28, -5.1);
  hug = new THREE.Group(); hug.position.set(2.0, 6.35, -5.62); hug.rotation.set(.1, 0, 1.75); scene.add(hug); mesh(new THREE.SphereGeometry(.3, 26, 18), skin, hug).scale.set(1.1, 1, .7); for (let i = 0; i < 4; i++) { const f = mesh(new THREE.CapsuleGeometry(.1, .34, 8, 14), skin, hug, -.24 + i * .16, .34 - Math.abs(i - 1.5) * .05, .05); f.rotation.z = (1.5 - i) * .1; } { const s = mesh(new THREE.CapsuleGeometry(.36, 1.1, 8, 24), robe, hug, 0, -.95, -.15); void s; }
  // 落ちてくる数字と「無罪」
  const steel = phys({ color: 0xd8dee2, metalness: .75, roughness: .3, clearcoat: .5 }), au = phys({ color: 0xffc31f, metalness: .72, roughness: .22, clearcoat: .8, emissive: 0x6a3f00, emissiveIntensity: .35 }), red = phys({ color: 0xb30d0a, roughness: .35, clearcoat: .7, clearcoatRoughness: .15 });
  const fit = (g, w) => { g.userData.k = Math.min(1.12, w / g.userData.w); return g; };
  n1 = fit(letters(yen(r.side.small.price) + '円', 2.1, steel), 3.3); n2 = fit(letters(yen(r.side.big.price) + '円', 2.45, au), 3.4); nv = fit(letters('無罪', 2.35, [red, phys({ color: 0xfff1cf, roughness: .35, clearcoat: .6 })], .02), 3.5); scene.add(n1, n2, nv);
  table = new THREE.Group(); scene.add(table); box(table, w2, 0, 1.2, 3.2, 5.6, .22, 1.5, .08); box(table, w1, 0, .5, 3.2, 5.2, 1.3, 1.2); box(table, gold, 0, .98, 3.84, 5.2, .06, .05, .02);
  // ほこりと紙ふぶき
  { const g = new THREE.PlaneGeometry(3.4, 3.4), a = tex(256, 256, (c) => { const q = c.createRadialGradient(128, 128, 0, 128, 128, 128); q.addColorStop(0, 'rgba(232,208,166,1)'); q.addColorStop(.45, 'rgba(226,198,152,.42)'); q.addColorStop(1, 'rgba(220,190,140,0)'); c.fillStyle = q; c.fillRect(0, 0, 256, 256); }); dust = new THREE.InstancedMesh(g, new THREE.MeshBasicMaterial({ map: a, transparent: true, opacity: .2, depthWrite: false }), 46); dust.renderOrder = 3; dust.frustumCulled = false; scene.add(dust);
    conf = new THREE.InstancedMesh(new THREE.PlaneGeometry(.15, .09), phys({ side: THREE.DoubleSide, roughness: .35, clearcoat: .6 }), 170); const cs = [0xffd91c, 0xd9291c, 0x0f7a56, 0xffffff, 0x5bb0dd].map((x) => new THREE.Color(x)); for (let i = 0; i < 170; i++) conf.setColorAt(i, cs[i % 5]); conf.frustumCulled = false; scene.add(conf); }
  // 光の中をただよう細かいほこり
  { const n = 260, q = rng(23), g = new THREE.BufferGeometry(), a = new Float32Array(n * 3); for (let i = 0; i < n; i++) { a[i * 3] = (q() - .5) * 5.4; a[i * 3 + 1] = q() * 11; a[i * 3 + 2] = (q() - .5) * 5; } g.setAttribute('position', new THREE.BufferAttribute(a, 3)); g.userData.p = a.slice();
    const d = tex(64, 64, (c) => { const r2 = c.createRadialGradient(32, 32, 0, 32, 32, 32); r2.addColorStop(0, 'rgba(255,240,210,1)'); r2.addColorStop(1, 'rgba(255,240,210,0)'); c.fillStyle = r2; c.fillRect(0, 0, 64, 64); });
    motes = new THREE.Points(g, new THREE.PointsMaterial({ map: d, size: .06, transparent: true, opacity: .55, depthWrite: false, blending: THREE.AdditiveBlending })); motes.frustumCulled = false; scene.add(motes); }
  // 光
  fill = new THREE.HemisphereLight(0xffdcb8, 0x2a120a, .5); scene.add(fill);
  const sp = (c, i, x, y, z, a, sh) => { const l = new THREE.SpotLight(c, i, 60, a, .6, 1.6); l.position.set(x, y, z); if (sh) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -.0004; l.shadow.normalBias = .03; l.shadow.radius = 4; } scene.add(l, l.target); return l; };
  key = sp(0xffe2b8, 0, -5, 13, 9, .5, true); spot = sp(0xfff1d6, 0, 0, 17, 2.5, .2, true); rim = sp(0x8fb4ff, 0, 5, 11, -8, .7, false);
  { const g = new THREE.ConeGeometry(2.9, 16, 48, 1, true); g.translate(0, -8, 0); halo = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { o: { value: .12 } }, vertexShader: 'varying vec3 n; varying vec3 e; varying float y; void main(){ n=normalize(normalMatrix*normal); vec4 p=modelViewMatrix*vec4(position,1.); e=normalize(-p.xyz); y=-position.y/16.; gl_Position=projectionMatrix*p; }', fragmentShader: 'uniform float o; varying vec3 n; varying vec3 e; varying float y; void main(){ float a=pow(abs(dot(n,e)),2.2)*o*(1.-y*.75); gl_FragColor=vec4(1.,.86,.62,a); }', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide })); halo.position.set(0, 17, 1); scene.add(halo); }
  cam = new THREE.PerspectiveCamera(38, 1080 / 1920, .3, 80);
  // 仕上げ: 手前と奥のぼけ・光のにじみ・四隅の暗さ・細かい粒子
  rt = new THREE.WebGLRenderTarget(864, 1536, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(864, 1536) });
  quad = new THREE.ShaderMaterial({ uniforms: { t: { value: rt.texture }, d: { value: rt.depthTexture }, f: { value: 10 }, ap: { value: 1 }, time: { value: 0 }, fl: { value: 0 }, dk: { value: 0 } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: `
    varying vec2 v; uniform sampler2D t, d; uniform float f, ap, time, fl, dk;
    float z(vec2 u){ float a=texture2D(d,u).x*2.-1.; return 2.*.3*80./(80.3-a*79.7); }
    float coc(float x){ return clamp(abs(1.-f/x)*ap*.028-.0012,0.,.011); }
    float h(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
    void main(){ float z0=z(v), r=coc(z0); vec3 c=min(texture2D(t,v).rgb,6.); float w=1.; vec3 b=vec3(0.);
      for(int i=1;i<20;i++){ float a=float(i)*2.39996+h(v*900.)*.9, q=sqrt(float(i)/20.); vec2 o=vec2(cos(a),sin(a)*.5625)*q; vec2 u=v+o*.011; float zs=z(u), rs=coc(zs); if(zs>z0) rs=min(rs,r); float k=smoothstep(q*.011-.0012,q*.011,rs); c+=min(texture2D(t,u).rgb,3.)*k; w+=k; b+=max(texture2D(t,v+o*.055).rgb-1.,0.); }
      c=c/w+min(b/19.,1.2)*.3; c*=.5*(1.-dk); vec2 e=(v-vec2(.5,.56))*vec2(.8,1.); c*=1.-1.25*pow(dot(e,e),1.05)*1.5; c+=fl; c=max(c,0.);
      c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); c=pow(clamp(c,0.,1.),vec3(1./2.2)); c=mix(vec3(dot(c,vec3(.3,.59,.11))),c,1.1); c+=(h(floor(v*vec2(1080.,1920.)/1.5)+fract(time*7.1)*77.)-.5)*.028; gl_FragColor=vec4(c,1.); }`, depthTest: false, toneMapped: false });
  qs = new THREE.Scene(); qs.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), quad)); qc = new THREE.Camera();
  const c = r.credit.split('・'), cr = '音声：' + c.slice(0, 2).join('・') + (c.length > 2 ? '<br>' + c.slice(2).join('・') : '');
  $('foot').innerHTML = `${r.date}時点・Yahoo!ショッピングの送料無料商品の値段。人と商品はCGです。<br>${cr}`; $('per').textContent = r.per;
  const cell = (x, w) => `<div class="${w ? 'win' : ''}">${x.total}で${yen(x.pay)}円<br><span class="n">${yen(x.price)}</span>円<br>${r.per}</div>`; $('cmp').innerHTML = cell(r.side.small, 0) + cell(r.side.big, 1);
  $('ssm').innerHTML = `Yahoo!ショッピングの送料無料${r.count}商品を比べた中での最安値<br>${r.date}時点。価格は変わります。`; $('csm').innerHTML = `${r.date}時点。購入前に販売ページで確認してください。<br>${cr}`;
};

const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), HIDE = new THREE.Matrix4().makeScale(0, 0, 0);
window.render = (t) => {
  const m = R.mark, l = [...R.lines].reverse().find((x) => t >= x.start - .1) || R.lines[0], k = l.scene, big = k === 'site' || k === 'cta', show = (id, v) => { $(id).style.opacity = v ? 1 : 0; };
  show('site', k === 'site'); show('cta', k === 'cta'); show('foot', !big); show('sub', !big); document.querySelector('.head').style.color = big ? 'var(--ink)' : '#fff';
  const at = (x) => t - S[x].start + .1;
  // どの絵を見せるか
  const shot = k === 'hook' ? (t < m.face ? 'j0' : 'dock') : k === 'charge' ? 'j1' : k === 'confess' || k === 'reply' ? 'cmp' : k === 'verdict' ? (t < S.verdict.cut ? 'jd' : 'free') : k;
  show('cry', shot === 'j0'); $('cry').style.transform = `rotate(-4deg) scale(${1 + .1 * Math.exp(-Math.pow((t - .13) / .05, 2))})`;
  show('sin', shot === 'j1'); $('sin').style.transform = `rotate(-3deg) scale(${1 + .7 * (1 - out((t - S.charge.start - .28) / .2))})`; if (shot === 'j1' && t < S.charge.start + .28) $('sin').style.opacity = 0;
  show('obj', k === 'object' && t < S.object.cut); if (k === 'object') $('obj').style.transform = `rotate(-5deg) scale(${1 + .6 * (1 - out(at('object') / .2))}) translate(${Math.sin(t * 90) * 7}px,${Math.cos(t * 80) * 6}px)`;
  show('per', shot === 'cmp'); show('cmp', k === 'gag'); $('cmp').style.transform = `translateY(${(1 - out(at('gag') / .25)) * -60}px)`;
  if (big) { const cq = t - S.cta.voice_end + 1.1; document.querySelectorAll('.ask div').forEach((e, i) => { const b = c01((cq - i * .45) / .35); e.style.transform = `translateY(${-26 * Math.sin(b * PI)}px)`; }); return; }
  const cmpS0 = shot === 'cmp'; $('sub').textContent = shot === 'j0' ? '' : shot === 'dock' || cmpS0 ? '' : k === 'object' && t < S.object.cut ? '' : k === 'verdict' ? (t < S.verdict.cut ? l.sub0 : '') : l.sub;
  const lv = R.env[Math.min(R.env.length - 1, Math.max(0, Math.round(t * 30)))] || 0, talk = (w) => (l.who === w && t <= l.voice_end ? lv : 0), blink = (o) => (((t + o) % 2.9) < .13 ? 1 : 0);
  const near = m.hits.reduce((a, h) => (Math.abs(t - h) < Math.abs(t - a) ? h : a), -9), dq = t - near, hit = dq < 0 ? Math.pow(c01(1 + dq / .13), 2) : Math.exp(-dq * 5) * (dq < .05 ? 1 : .92);
  const booms = [...m.hits.map((h) => [h, .55]), [m.s1, 1], [m.s2, 1.7], [m.sv, 1.5]], sh = booms.reduce((a, [h, g]) => a + (t >= h && t < h + .5 ? g * Math.pow(1 - (t - h) / .5, 2) : 0), 0);
  // 立ち位置。値段を比べる場面は、2人を数字の後ろに並べる
  const cmpS = shot === 'cmp', gag = shot === 'gag'; dock.visible = !gag; standA.visible = true; standA.position.set(cmpS ? -1.3 : -4.6, cmpS ? .9 : 0, cmpS ? -.6 : .6); dock.position.set(cmpS ? 1.12 : 0, cmpS || shot === 'free' ? .82 : 0, cmpS ? -.6 : 0);
  const crush = c01((t - m.s2) / .1), cower = cmpS ? c01((t - m.s1) / .2) : 0, up2 = cmpS && t > m.s2 ? 1 : 0;
  const by = k === 'object' ? .55 * Math.sin(c01(at('object') / .32) * PI) : shot === 'free' ? Math.abs(Math.sin((t - S.verdict.cut) * 6.5)) * .55 * Math.exp(-(t - S.verdict.cut) * .7) : up2 ? .5 * Math.sin(c01((t - m.s2) / .35) * PI) : 0;
  const fear = shot === 'dock' ? Math.sin(t * 62) * .018 : 0;
  B.position.set(gag ? 1.62 : dock.position.x + fear, gag ? 5.1 : dock.position.y + 1.28 + by, gag ? -6.4 : dock.position.z); B.scale.setScalar(gag ? .62 : cmpS ? .85 : shot === 'free' ? .92 : 1); table.visible = cmpS || shot === 'free'; tagB.visible = !gag && !cmpS; tagA.visible = !cmpS; hug.visible = gag; const tb = talk('big'), sq = 1 + tb * .035 - (by > .02 ? -.05 : 0); B.userData.i.scale.set(2 - sq, sq, 2 - sq); B.rotation.set(0, gag ? -.25 : cmpS ? -.1 : 0, gag ? .16 + Math.sin(t * 3) * .02 : Math.sin(t * 2.2) * .02 + (k === 'object' ? -.09 * out(at('object') / .15) : 0));
  const shk = shot === 'cmp' && t > m.s1 ? Math.sin(t * 58) * .025 : 0; A.position.set(standA.position.x + shk, standA.position.y + 1.28 + (cmpS && t > m.s1 ? .35 * Math.sin(c01((t - m.s1) / .3) * PI) : 0) + Math.abs(talk('small')) * .05, standA.position.z); const ta = talk('small'), sa = 1 + ta * .045 - cower * .07; A.userData.i.scale.set(2 - sa, sa, 2 - sa); A.rotation.set(0, cmpS ? .12 : .3, k === 'accuse' ? .05 + Math.sin(t * 9) * .03 : Math.sin(t * 2.6 + 1) * .025);
  // 表情
  B.userData.f.set(shot === 'dock' ? { open: 1.15, low: 0, brow: .28, bt: -.35, pup: .72, talk: .12, wide: .7, lx: Math.sin(t * 5) * .28, ly: .22 } : k === 'object' ? { open: .72, tilt: -.28, brow: -.18, bt: .42, talk: tb, wide: 1.25 } : cmpS ? (up2 ? { open: .55, tilt: -.12, low: .22, brow: .1, bt: -.05, talk: tb, wide: 1.15, blink: blink(.4), lx: -.3 } : { open: .6, tilt: -.1, brow: 0, bt: .15, lx: -.45, talk: 0, blink: blink(.4) }) : shot === 'free' ? { open: 1.1, low: .3, brow: .4, bt: -.3, pup: 1.2, ly: .1, talk: .6 + .3 * Math.sin(t * 14), wide: 1.4, smile: 1 } : gag ? { open: .85, low: .2, brow: .2, bt: -.15, lx: -.5, talk: .1, blink: blink(1) } : { open: .85, blink: blink(.4) });
  A.userData.f.set(cmpS ? { open: 1.1, low: 0, brow: .35, bt: -.45, pup: up2 ? .55 : .75, lx: up2 ? .4 : 0, ly: -.35, talk: up2 ? .75 : ta, wide: .85 } : k === 'accuse' ? { open: .72, tilt: -.25, brow: -.12, bt: .4, talk: ta, wide: 1.1, blink: 0, lx: at('accuse') > 1 ? .35 : 0 } : { open: .8, blink: blink(1.4), bt: .2, lx: .4 });
  A.userData.sw.forEach((d, i) => { d.visible = cmpS && t > m.s1; const q = ((t - m.s1) * .9 + i * .45) % 1; d.position.y = 2.45 - q * .9; });
  const tj = talk('judge'), soft = gag; J.position.z = -7.6 + (shot === 'j0' ? .55 : 0); J.userData.h.rotation.set(shot === 'j0' ? .2 : shot === 'jd' ? .16 : .06 + tj * .05, soft ? .18 : Math.sin(t * 1.3) * .03, soft ? -.16 + Math.sin(t * 3) * .02 : tj * .02);
  J.userData.f.set(soft ? { open: .1, low: .5, brow: .45, bt: -.25, talk: tj * .7, wide: 1.1, smile: 1 } : shot === 'j0' ? { open: .95, tilt: -.3, brow: -.12, bt: .5, talk: Math.max(tj, t < .24 ? .75 : 0), wide: 1.35, pup: .8, ly: -.12 } : { open: .62, tilt: -.2, brow: -.15, bt: .38, talk: tj, wide: 1.1, ly: -.15, blink: blink(.9) }); J.userData.blush.forEach((b) => { b.material.opacity = soft ? .3 : 0; });
  gavel.visible = !gag; gavel.userData.g.position.set(0, .48 + 1.45 * (1 - hit), 0); gavel.userData.g.rotation.set(0, .5, -.75 * (1 - hit) * -1 * 1);
  // 落ちてくる文字
  const drop = (g, t0, x, y, z) => { const q = (t - t0) / .16, K = g.userData.k; g.visible = q > -1; const d = q < 0 ? 9 * Math.pow(-q, 1.4) : .16 * Math.abs(Math.sin(q * 1.9)) * Math.exp(-q * .9), s = q < 0 ? 1.12 : 1 - .16 * Math.exp(-q * 1.1) * Math.cos(q * 2.4); g.position.set(x, y + d, z); g.scale.set(K * (2 - s), K * s, K); };
  if (cmpS) { drop(n1, m.s1, 0, 1.32, 3.2); drop(n2, m.s2, 0, 1.5, 3.3); if (crush > 0) { n1.scale.y = n1.userData.k * (1 - .9 * crush); n1.scale.x = n1.userData.k * (1 + .22 * crush); n1.scale.z = 1 + crush * .8; n1.position.y = 1.32; } } else n1.visible = n2.visible = false;
  if (shot === 'free') drop(nv, m.sv, 0, 1.32, 3.2); else nv.visible = false;
  const ds = cmpS ? (t >= m.s2 ? m.s2 : m.s1) : shot === 'free' ? m.sv : -9, dt = t - ds, q = rng(5); for (let i = 0; i < 46; i++) { const a = q() * PI * 2, v = 1.2 + q() * 2.4, s0 = .22 + q() * .4; if (dt < 0 || dt > 1.3 || ds < 0) { dust.setMatrixAt(i, HIDE); q(); continue; } const e = 1 - Math.exp(-dt * 4), f = 1 - c01(dt / 1.3); E.set(0, 0, 0); Q.setFromEuler(E); M.compose(V(Math.cos(a) * (1.9 + v * e), .1 + 1.35 + q() * 1.1 * e, 3.4 + Math.sin(a) * (.5 + v * .55 * e)), Q, V(1, 1, 1).multiplyScalar(s0 * (.5 + e) * f)); dust.setMatrixAt(i, M); } dust.instanceMatrix.needsUpdate = true;
  const vq = t - S.verdict.cut, q2 = rng(17); conf.visible = shot === 'free'; if (conf.visible) { for (let i = 0; i < 170; i++) { const x = (q2() - .5) * 7, y0 = 4 + q2() * 7, z = -1 + q2() * 6, v = 1.5 + q2() * 1.6, w = q2() * 9; E.set(vq * 5 + w, vq * 3 + w, vq * 4); Q.setFromEuler(E); M.compose(V(x + Math.sin(vq * 3 + w) * .4, y0 - vq * v, z), Q, V(1, 1, 1)); conf.setMatrixAt(i, M); } conf.instanceMatrix.needsUpdate = true; }
  // 光。被告にスポットが「バン」と当たる、判決の前は真っ暗
  const on = shot === 'dock' ? c01((t - m.face - .06) / .05) : 1, isJ = shot[0] === 'j' || gag; halo.visible = !isJ && !cmpS && shot !== 'accuse'; halo.material.uniforms.o.value = (shot === 'free' ? .1 : .2) * on; halo.position.x = 0;
  spot.position.set(cmpS ? 0 : isJ ? 0 : shot === 'accuse' ? -4.6 : 0, 17, isJ ? 1 : 4.5); spot.target.position.set(shot === 'accuse' ? -4.6 : 0, isJ ? 7 : 1.5, isJ ? -7 : cmpS ? 1.5 : .3); spot.angle = cmpS ? .3 : isJ ? .22 : .2; spot.intensity = (shot === 'dock' ? 900 : shot === 'jd' ? 620 : isJ ? 170 : cmpS ? 480 : 600) * on;
  key.position.set(isJ ? -4 : -5, isJ ? 8.6 : 7, isJ ? 1 : 11); key.target.position.set(shot === 'accuse' ? -4.6 : 0, isJ ? 7.4 : 2.6, isJ ? -7 : 0); key.intensity = shot === 'dock' ? 55 * on : shot === 'jd' ? 12 : shot === 'j0' ? 200 : isJ ? 165 : shot === 'free' ? 420 : 300;
  rim.position.set(4.6, isJ ? 11 : 8, isJ ? -9 : -7); rim.target.position.set(shot === 'accuse' ? -4.6 : 0, isJ ? 7.5 : 3, isJ ? -7.4 : 0); rim.intensity = shot === 'jd' ? 170 : isJ ? 190 : 420 * (shot === 'dock' ? .7 * on + .1 : 1); fill.intensity = shot === 'jd' ? .05 : shot === 'dock' ? .12 : shot === 'free' ? 1.1 : .55; st.scene.environmentIntensity = shot === 'jd' ? .05 : shot === 'dock' ? .1 : shot === 'free' ? .4 : .24;
  // 布のゆれ（木づちや数字が落ちると、風で大きくゆれる）とほこり
  { const c = cloth.geometry.attributes.position, wind = .05 + booms.reduce((b, [h, g]) => b + (t >= h ? g * .16 * Math.exp(-(t - h) * 1.8) : 0), 0); for (let i = 0; i < c.count; i++) { const x = c.getX(i), y = c.getY(i), low = c01((6.5 - y) / 13); c.setZ(i, Math.sin(x * 9 + Math.sin(t * .9 + y * .35) * .5 * low) * .16 + Math.sin(t * 2.3 + x * 1.1 + y * .5) * wind * low); } c.needsUpdate = true; cloth.geometry.computeVertexNormals(); }
  motes.visible = halo.visible || shot === 'accuse' || shot === 'jd'; if (motes.visible) { const g = motes.geometry, p = g.userData.p, c = g.attributes.position; for (let i = 0; i < c.count; i++) c.setXYZ(i, p[i * 3] + Math.sin(t * .5 + i) * .25, (p[i * 3 + 1] + 11 - t * (.08 + (i % 7) * .02)) % 11, p[i * 3 + 2] + Math.cos(t * .4 + i * 2) * .2); c.needsUpdate = true; motes.position.set(shot === 'accuse' ? -4.6 : 0, shot === 'jd' ? 4 : 0, shot === 'jd' ? -4.5 : 1); motes.material.opacity = .55 * on; }
  // カメラ
  const p0 = { j0: [[-.75, 6.6, .3], [.32, 7.35, -7], 42, 7], dock: [[0, 2.7, 11.5], [0, 3.35, 0], 36, 11], j1: [[1.1, 6.7, 1.8], [.35, 7.25, -7], 38, 8.6], accuse: [[-3.2, 2.9, 9.2], [-4.55, 2.2, .6], 38, 8.2], object: [[.7, 1.9, 7.4], [0, 2.42, 0], 51, 6.4], cmp: [[0, 3.6, 15.2], [0, 2.3, 0], 32, 12], jd: [[0, 6.9, 1.6], [0, 7.35, -7], 34, 8.2], free: [[0, 3.3, 15], [0, 2.5, 0], 33, 12.6], gag: [[.45, 7.9, 4.6], [.62, 7.75, -7], 36, 11.2] }[shot];
  const t0 = { j0: 0, dock: m.face, free: S.verdict.cut, cmp: S.confess.start - .1 }[shot] ?? l.start - .1, e = t - t0, pos = V(...p0[0]), look = V(...p0[1]), dolly = { j0: 1.3, dock: .55, jd: .5, j1: .4, object: .9, accuse: .5, gag: .35, free: .4, cmp: .25 }[shot]; pos.lerp(look, .035 * dolly * Math.min(e, 4)); pos.x += Math.sin(t * .9) * .05; pos.y += Math.sin(t * 1.23) * .04;
  cam.fov = p0[2] * (1 + .1 * (1 - out(e / .22))) - (cmpS && t > m.s2 ? 2 * Math.exp(-(t - m.s2) * 3) : 0); cam.position.copy(pos); cam.lookAt(look); cam.rotation.z += { j0: .07, object: -.09, accuse: .03 }[shot] || 0; cam.position.x += Math.sin(t * 93) * .09 * sh; cam.position.y += Math.cos(t * 81) * .13 * sh; cam.rotation.z += Math.sin(t * 71) * .008 * sh; cam.updateProjectionMatrix();
  quad.uniforms.f.value = p0[3]; quad.uniforms.ap.value = cmpS || shot === 'free' ? .55 : 1.1; quad.uniforms.time.value = Math.floor(t * 15) / 15; quad.uniforms.fl.value = [m.s2, m.sv].reduce((a, h) => a + (t >= h && t < h + .12 ? .5 * (1 - (t - h) / .12) : 0), 0);
  st.gl.setRenderTarget(rt); st.gl.render(st.scene, cam); st.gl.setRenderTarget(null); st.gl.render(qs, qc);
};
