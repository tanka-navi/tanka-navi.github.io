// 「1,000円で、どれだけ買える？」（D77）。物理計算（sim.mjs）の結果を、時刻に合わせて描く。
import { THREE, stage, tex, bottleParts, labelTex, yen, $, ease, out, c01 } from './common.js';
let R, S = {}, st, cam, parts, spots = [];
const V = (x, y, z) => new THREE.Vector3(x, y, z);

window.init = (r) => {
  R = window.R = r; r.lines.forEach((l) => { S[l.scene] = l; });
  const sim = r.sim; st = stage($('gl'), 1080, 1920, { exposure: .92, env: .42 });
  const { scene } = st; scene.background = new THREE.Color(0xf5c400);
  // 継ぎ目のない黄色い撮影台
  const prof = []; for (let i = 0; i <= 24; i++) { const a = i / 24 * Math.PI / 2; prof.push([-9 - Math.sin(a) * 7, 7 - Math.cos(a) * 7]); }
  const pts = [[16, 0], ...prof, [-16, 40]], pos = [], idx = [];
  pts.forEach(([z, y]) => pos.push(-60, y, z, 60, y, z)); for (let i = 0; i < pts.length - 1; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const floor = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0xffcf0a, roughness: .7, side: THREE.DoubleSide, envMapIntensity: .8 })); floor.receiveShadow = true; scene.add(floor);
  const key = new THREE.DirectionalLight(0xfff1d6, 3.0); key.position.set(-7, 15, 9); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 7; key.shadow.bias = -.0006; key.shadow.normalBias = .02;
  Object.assign(key.shadow.camera, { left: -9, right: 9, top: 12, bottom: -7, near: 1, far: 45 }); scene.add(key, new THREE.HemisphereLight(0xffffff, 0xffd65a, .4));
  // 透明な箱
  const { X, IN, H } = sim, wall = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: .05, transparent: true, opacity: .13, depthWrite: false, envMapIntensity: 1.6 }), edge = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .3, transparent: true, opacity: .85 });
  const add = (geo, m, x, y, z, order = 3) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.renderOrder = order; scene.add(o); return o; };
  for (const [cx, side] of [[-X, 'a'], [X, 'b']]) {
    const o = IN + .04, e = .035;
    for (const d of [-1, 1]) { add(new THREE.BoxGeometry(.08, H, 2 * o), wall, cx + d * o, H / 2, 0); add(new THREE.BoxGeometry(2 * o, H, .08), wall, cx, H / 2, d * o); }
    for (const a of [-1, 1]) for (const b of [-1, 1]) add(new THREE.BoxGeometry(e * 2, H, e * 2), edge, cx + a * o, H / 2, b * o, 4);
    for (const y of [.03, H]) for (const d of [-1, 1]) { add(new THREE.BoxGeometry(2 * o, e * 2, e * 2), edge, cx, y, d * o, 4); add(new THREE.BoxGeometry(e * 2, e * 2, 2 * o), edge, cx + d * o, y, 0, 4); }
    const base = add(new THREE.BoxGeometry(2 * o, .08, 2 * o), new THREE.MeshStandardMaterial({ color: 0xfafafa, roughness: .4 }), cx, .04, 0, 0); base.castShadow = base.receiveShadow = true;
    // 箱の前に立てた値札
    const p = r.side[side], t = tex(900, 520, (c, w, h) => {
      c.fillStyle = '#fff'; c.fillRect(0, 0, w, h); c.strokeStyle = '#17201c'; c.lineWidth = 26; c.strokeRect(13, 13, w - 26, h - 26); c.textAlign = 'center'; c.fillStyle = '#17201c';
      c.font = '700 96px "Noto Sans CJK JP"'; c.fillText(r.per, w / 2, 150); c.font = '800 300px Num'; const n = yen(p.price), tw = c.measureText(n).width; c.fillText(n, w / 2 - 50, 430); c.font = '700 110px "Noto Sans CJK JP"'; c.fillText('円', w / 2 + tw / 2 + 20, 430);
    });
    const sign = new THREE.Mesh(new THREE.BoxGeometry(1.75, 1.01, .05), [0, 1, 2, 3, 4, 5].map((i) => new THREE.MeshStandardMaterial(i === 4 ? { map: t, roughness: .55 } : { color: 0xffffff })));
    sign.position.set(cx, .5, IN + .62); sign.rotation.x = -.16; sign.castShadow = true; scene.add(sign);
  }
  parts = bottleParts(labelTex(r.name)).map(([geo, m, order]) => { const im = new THREE.InstancedMesh(geo, m, sim.na + sim.nb); im.castShadow = order < 2; im.receiveShadow = order === 0; im.renderOrder = order; im.frustumCulled = false; scene.add(im); return im; });
  cam = new THREE.PerspectiveCamera(40, 1080 / 1920, .1, 200);
  $('n1').textContent = r.side.a.n; $('n2').textContent = r.side.b.n;
  $('ttl').innerHTML = `<b>${yen(r.yen)}円</b>ぶんの<br>${r.name}、<br>どれだけ違う？`;
  $('tk1').innerHTML = $('tk2').innerHTML = `${yen(r.yen)}円ぶん`;
  $('diff').innerHTML = `同じ${yen(r.yen)}円ぶんで <b>${r.side.b.n - r.side.a.n}本</b> の差`;
  $('foot').innerHTML = `${r.date}時点・Yahoo!ショッピングの送料無料商品の${r.per}の値段で計算。<br>まとめ買い商品の${yen(r.yen)}円ぶんを500mLボトルに換算。絵はCGです。<br>音声：${r.credit}`;
  $('ssm').innerHTML = `Yahoo!ショッピングの送料無料${r.count}商品を比べた中での最安値<br>${r.date}時点。価格は変わります。`; $('csm').innerHTML = `${r.date}時点。購入前に販売ページで確認してください。<br>音声：${r.credit}`;
};

const Q = new THREE.Quaternion(), M = new THREE.Matrix4(), ONE = V(1, 1, 1), ZERO = V(0, 0, 0);
function pose(ts) {
  const { sim } = R, f = Math.max(0, Math.min(sim.rec[0].length - 1.001, ts * sim.fps)), i = Math.floor(f), k = f - i, q2 = new THREE.Quaternion();
  for (let n = 0; n < sim.rec.length; n++) {
    const a = sim.rec[n][i], b = sim.rec[n][i + 1] || a;
    if (!a || ts < 0) M.compose(ZERO, Q.identity(), ZERO); else { Q.set(a[3], a[4], a[5], a[6]).slerp(q2.set(b[3], b[4], b[5], b[6]), k); M.compose(V(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k), Q, ONE); }
    parts.forEach((p) => p.setMatrixAt(n, M));
  }
  parts.forEach((p) => { p.instanceMatrix.needsUpdate = true; });
}
window.render = (t) => {
  const l = [...R.lines].reverse().find((x) => t >= x.start - .1) || R.lines[0], k = l.scene, { sim } = R, X = sim.X, big = k === 'site' || k === 'cta';
  const ts = k === 'hook' ? sim.ta + 1.3 + t * .85 : t < S.b.start + S.b.drop ? Math.min(sim.ta, t - S.a.start - S.a.drop) : sim.ta + t - S.b.start - S.b.drop;
  const count = (a, b) => { let n = 0; for (let i = a; i < b; i++) if (ts > sim.spawn[i] + .55) n++; return n; }, na = count(0, sim.na), nb = count(sim.na, sim.na + sim.nb);
  if (!big) {
    pose(ts);
    // カメラ: 全体 → 左に寄る → 右に寄る → 引いて並べる
    const W0 = [V(0, 5.4, 21), V(0, 2.75, 0)], A = [V(-X - .5, 4.2, 15.2), V(-X, 1.55, 0)], B = [V(X - .5, 4.6, 16.6), V(X + .05, 1.95, 0)], E = [V(0, 5.2, 20.5), V(0, 1.6, 0)];
    const mix = (p, q, x) => [p[0].clone().lerp(q[0], x), p[1].clone().lerp(q[1], x)];
    let c = mix(W0, A, ease((t - S.a.start + .1) / .8)); if (t > S.b.start - .1) c = mix(A, B, ease((t - S.b.start + .1) / .7)); if (t > S.cmp.start - .1) c = mix(B, E, ease((t - S.cmp.start + .1) / .7));
    const push = 1 - .035 * c01((t - (S[k[0]] || l).start) / 4.5); c[0].sub(c[1]).multiplyScalar(push).add(c[1]);
    const last = sim.hits.filter((h) => h[0] <= ts && ts - h[0] < .16 && h[1] > 700).at(-1); if (last && 'abh'.includes(k[0])) c[0].y += Math.sin((ts - last[0]) * 70) * .03 * (1 - (ts - last[0]) / .16);
    cam.position.copy(c[0]); cam.lookAt(c[1]); st.gl.render(st.scene, cam);
  }
  const show = (id, v) => { $(id).style.opacity = v ? 1 : 0; };
  show('ttl', k === 'hook'); show('cnt', (k[0] === 'a' && na > 0) || (k[0] === 'b' && nb > 0)); show('cmp', k === 'cmp'); show('sub', !big && l.sub && t < l.voice_end + .5); show('foot', !big);
  $('ttl').style.transform = `scale(${1 + .12 * (1 - out(t / .3))})`;
  const n = k[0] === 'b' ? nb : na, base = k[0] === 'b' ? sim.na : 0; if (n) { $('num').textContent = n; $('cnt').style.transform = `scale(${1 + .16 * (1 - out((ts - sim.spawn[base + n - 1] - .55) / .14))})`; }
  if (k === 'cmp') document.querySelectorAll('#cmp > div').forEach((e, i) => { const q = (t - S.cmp.start - .35 - i * .25) / .25; e.style.opacity = q > 0 ? 1 : 0; e.style.transform = `translateX(-50%) scale(${1 + .5 * (1 - out(q))})`; });
  $('sub').textContent = l.sub; show('site', k === 'site'); show('cta', k === 'cta');
  const cq = t - S.cta.voice_end + 1.1; document.querySelectorAll('.ask div').forEach((e, i) => { const b = c01((cq - i * .45) / .35); e.style.transform = `translateY(${-26 * Math.sin(b * Math.PI)}px)`; });
};
