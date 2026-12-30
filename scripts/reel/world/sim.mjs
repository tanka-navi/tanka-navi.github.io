// 「1,000円の山」の物理計算。使い方: node sim.mjs <左の本数> <右の本数> <出力.json>
// 計算は毎回同じ結果になる（乱数の種を固定）。ぶつかった時刻と強さも残し、音づくりに使う。
import fs from 'node:fs';
import RAPIER from '@dimforge/rapier3d-compat';
const [na, nb, outFile] = [+process.argv[2], +process.argv[3], process.argv[4]];
await RAPIER.init();
let s = 20261230; const rnd = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
const W = new RAPIER.World({ x: 0, y: -48, z: 0 }), HZ = 120, FPS = 30; W.timestep = 1 / HZ;
const q = new RAPIER.EventQueue(true), box = (x, y, z, hx, hy, hz) => W.createCollider(RAPIER.ColliderDesc.cuboid(hx, hy, hz).setTranslation(x, y, z).setFriction(.5).setRestitution(.15));
box(0, -.5, 0, 40, .5, 40);
const X = 1.78, IN = 1.36, H = 3.1;
// あふれた分が画面の外へ転がらないよう、見えない囲いを置く
box(0, 7, 0, .3, 7, 12); box(3.95, 7, 0, .05, 7, 12); box(-3.95, 7, 0, .05, 7, 12); box(0, 7, -2.6, 12, 7, .05); box(0, 7, 3.0, 12, 7, .05);
for (const cx of [-X, X]) { box(cx, .04, 0, IN, .04, IN); for (const d of [-1, 1]) { box(cx + d * (IN + .04), H / 2, 0, .04, H / 2, IN + .08); box(cx, H / 2, d * (IN + .04), IN + .08, H / 2, .04); } }
const bodies = [], hits = [], n = na + nb, gapA = .16, gapB = .13, ta = na * gapA + 1.7, total = ta + nb * gapB + 2.2;
const spawn = (i) => (i < na ? i * gapA : ta + (i - na) * gapB);
const rec = Array.from({ length: n }, () => []);
for (let k = 0, step = Math.round(HZ / FPS); k <= total * HZ; k++) {
  const t = k / HZ;
  while (bodies.length < n && spawn(bodies.length) <= t) {
    const i = bodies.length, cx = i < na ? -X : X, a = rnd() * 6.28, tilt = 1.1 + rnd() * .5;
    const b = W.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(cx + (rnd() - .5) * .7, 9.5, (rnd() - .5) * .7).setLinvel(0, -9, 0)
      .setRotation({ x: Math.sin(tilt / 2) * Math.cos(a), y: 0, z: Math.sin(tilt / 2) * Math.sin(a), w: Math.cos(tilt / 2) })
      .setAngvel({ x: rnd() * 6 - 3, y: rnd() * 4 - 2, z: rnd() * 6 - 3 }).setCcdEnabled(true).setAngularDamping(1.6).setLinearDamping(.05));
    W.createCollider(RAPIER.ColliderDesc.roundCylinder(.95, .28, .05).setDensity(1).setFriction(.35).setRestitution(.16).setTranslation(0, -.05, 0)
      .setActiveEvents(RAPIER.ActiveEvents.CONTACT_FORCE_EVENTS).setContactForceEventThreshold(260), b);
    bodies.push(b);
  }
  W.step(q);
  q.drainContactForceEvents((e) => { hits.push([+t.toFixed(3), Math.round(e.maxForceMagnitude())]); });
  if (k % step === 0) for (let i = 0; i < n; i++) {
    if (!bodies[i]) { rec[i].push(0); continue; }
    const p = bodies[i].translation(), r = bodies[i].rotation(); rec[i].push([p.x, p.y, p.z, r.x, r.y, r.z, r.w].map((v) => +v.toFixed(3)));
  }
}
// 近い時刻のぶつかりは、いちばん強いものだけ残す
const kept = []; for (const h of hits) { const l = kept.at(-1); if (l && h[0] - l[0] < .035) { if (h[1] > l[1]) l[1] = h[1]; } else kept.push([...h]); }
const out = (list, cx) => list.filter((b) => { const p = b.translation(); return Math.abs(p.x - cx) > IN || Math.abs(p.z) > IN; }).length;
const spill = [out(bodies.slice(0, na), -X), out(bodies.slice(na), X)];
fs.writeFileSync(outFile, JSON.stringify({ X, IN, H, spill, fps: FPS, na, nb, ta, total, spawn: rec.map((_, i) => +spawn(i).toFixed(3)), hits: kept, rec }));
const last = rec.map((r) => r.at(-1)), prev = rec.map((r) => r.at(-6));
console.log(`sim: ${n}本 ${total.toFixed(1)}秒 / 音 ${kept.length} / あふれた 左${spill[0]} 右${spill[1]}本 / 最後の動き ${Math.max(...last.map((p, i) => Math.hypot(p[0] - prev[i][0], p[1] - prev[i][1], p[2] - prev[i][2]))).toFixed(3)}`);
