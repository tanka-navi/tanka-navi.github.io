// 「深夜の防犯カメラ」（D77）。閉店後の売り場で、値札がひとりでに裏返る。CGの作り話だと画面に書く。
import { THREE, stage, tex, bottleParts, labelTex, yen, $, ease, out, c01, rng } from './common.js';
const V = (x, y, z) => new THREE.Vector3(x, y, z), S = {};
let R, st, cam, parts, signs = [], lamps = [], torch, slots = [], rt, quad, qs, qc, spotT;

window.init = (r) => {
  R = window.R = r; r.lines.forEach((l) => { S[l.scene] = l; });
  st = stage($('gl'), 1080, 1920, { exposure: 1.15, env: .1 }); const { scene } = st; scene.background = new THREE.Color(0x050607); scene.fog = new THREE.Fog(0x050607, 22, 46);
  const std = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: .7, ...o });
  const add = (geo, m, x, y, z, ry = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.rotation.y = ry; o.castShadow = o.receiveShadow = true; scene.add(o); return o; };
  // 床（つやのあるタイル）
  const tile = tex(1024, 1024, (c, w) => { c.fillStyle = '#c9ccc8'; c.fillRect(0, 0, w, w); const q = rng(5); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const v = 196 + q() * 18; c.fillStyle = `rgb(${v},${v + 2},${v - 2})`; c.fillRect(i * 256 + 2, j * 256 + 2, 252, 252); } });
  tile.wrapS = tile.wrapT = THREE.RepeatWrapping; tile.repeat.set(7, 7);
  const fl = add(new THREE.PlaneGeometry(80, 80), std(0x9aa09c, { map: tile, roughness: .3, envMapIntensity: .3 }), 0, 0, 0); fl.rotation.x = -Math.PI / 2;
  // 奥と左右の棚。商品は無地の箱・缶・袋（実在の商品に似せない）
  const q = rng(77), boxG = new THREE.BoxGeometry(1, 1, 1), canG = new THREE.CylinderGeometry(.5, .5, 1, 14), greys = [0xe8e2d2, 0xb7c4c9, 0x8fa39a, 0xd9b98a, 0x6d7f8c, 0xc98f7a, 0xf2f2ee], items = [[], []];
  const shelf = (x, z, ry, w) => {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = ry; scene.add(g);
    const m = std(0xdfe3e2), p = (gx, gy, gz, sx, sy, sz, mt = m) => { const o = new THREE.Mesh(boxG, mt); o.position.set(gx, gy, gz); o.scale.set(sx, sy, sz); o.castShadow = o.receiveShadow = true; g.add(o); };
    p(0, 3.6, -.9, w, 7.2, .12, std(0xaab0b0)); for (const s of [-1, 1]) p(s * w / 2, 3.6, 0, .12, 7.2, 1.9);
    g.updateMatrixWorld();
    for (let lv = 0; lv < 5; lv++) {
      const y = .35 + lv * 1.45; p(0, y, 0, w, .1, 1.8); p(0, y - .02, .93, w, .2, .04, std(0xf6f6f0));
      for (let sx = -w / 2 + .25; sx < w / 2 - .5;) { const kind = q() < .45 ? 1 : 0, iw = kind ? .5 : .45 + q() * .5, ih = .55 + q() * .6, n = 2 + Math.floor(q() * 4), col = greys[Math.floor(q() * greys.length)]; for (let k = 0; k < n && sx < w / 2 - .5; k++) { if (q() > .06) items[kind].push([new THREE.Matrix4().compose(V(sx + iw / 2, y + .05 + ih / 2, .35 + q() * .08), new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), (q() - .5) * .12), V(iw * .92, ih, kind ? iw * .92 : .8)).premultiply(g.matrixWorld), col]); sx += iw + .03; } }
    }
  };
  shelf(0, -9.5, 0, 17); shelf(-7.2, 0, Math.PI / 2, 17); shelf(7.2, 0, -Math.PI / 2, 17);
  [boxG, canG].forEach((g, k) => { const im = new THREE.InstancedMesh(g, std(0xffffff, { roughness: .55 }), items[k].length); items[k].forEach(([m, c], i) => { im.setMatrixAt(i, m); im.setColorAt(i, new THREE.Color(c)); }); im.castShadow = im.receiveShadow = true; scene.add(im); });
  // 天井の案内板
  const hang = tex(1024, 256, (c, w, h) => { c.fillStyle = '#17473a'; c.fillRect(0, 0, w, h); c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.font = '900 150px "Noto Sans CJK JP"'; c.fillText(`${r.name}売り場`, w / 2, h / 2 + 6, w * .9); });
  add(new THREE.PlaneGeometry(6, 1.5), new THREE.MeshStandardMaterial({ map: hang, roughness: .6 }), 0, 8.4, -8.2);
  // 真ん中の特売台が2つ
  slots = [[], []];
  for (const [k, cx] of [[0, -2.05], [1, 2.05]]) {
    add(new THREE.BoxGeometry(3.3, 1.5, 2.9), std(0xb58d5a), cx, .75, 0); add(new THREE.BoxGeometry(3.45, .12, 3.05), std(0xf3efe2), cx, 1.55, 0);
    const n = r.side[k].units, cols = n > 9 ? 4 : n > 4 ? 3 : 2, rows = Math.ceil(n / cols);
    for (let i = 0; i < n; i++) { const c = i % cols, ro = Math.floor(i / cols); slots[k].push([cx + (c - (cols - 1) / 2) * .76, 1.61 + 1.06, (ro - (rows - 1) / 2) * .8 - .3, k * 50 + i]); }
    const face = (a, b, inv) => tex(900, 560, (c, w, h) => { c.fillStyle = inv ? '#17201c' : '#fff'; c.fillRect(0, 0, w, h); c.strokeStyle = inv ? '#fff' : '#17201c'; c.lineWidth = 24; c.strokeRect(24, 24, w - 48, h - 48); c.fillStyle = inv ? '#fff' : '#17201c'; c.textAlign = 'center'; c.font = '900 116px "Noto Sans CJK JP"'; c.fillText(a, w / 2, 178); c.font = '800 330px Num'; const s = yen(b), tw = c.measureText(s).width; c.fillText(s, w / 2 - 55, 480); c.font = '900 116px "Noto Sans CJK JP"'; c.fillText('円', w / 2 + tw / 2 + 16, 480); });
    const g = new THREE.Group(); g.position.set(cx, 1.62 + .78, 1.42); g.rotation.x = -.2; scene.add(g);
    const card = new THREE.Mesh(new THREE.BoxGeometry(2.3, 1.43, .06), [0, 1, 2, 3, 4, 5].map((i) => new THREE.MeshStandardMaterial(i === 4 ? { map: face(r.side[k].amount, r.side[k].total), roughness: .6 } : i === 5 ? { map: face(r.per, r.side[k].price, true), roughness: .6 } : { color: 0xffffff }))); card.castShadow = true; g.add(card); signs.push(card);
  }
  const all = slots.flat(); parts = bottleParts(labelTex(r.name)).map(([geo, m, o]) => { if (o === 1) { m = m.clone(); m.color.set(r.tint); m.opacity = .92; } const im = new THREE.InstancedMesh(geo, m, all.length); im.castShadow = o < 2; im.renderOrder = o; im.frustumCulled = false; scene.add(im); return im; });
  // 明かり: 非常灯のような弱い光・ちらつく蛍光灯・警備員の懐中電灯
  scene.add(new THREE.HemisphereLight(0xcfe0ff, 0x30352f, .07));
  for (const z of [-5, 3]) { const l = new THREE.SpotLight(0xf0f6ff, 260, 40, 1.05, .8, 2); l.position.set(z < 0 ? -1.5 : 1.5, 13, z); l.target.position.set(0, 0, z < 0 ? -6 : 0); l.castShadow = true; l.shadow.mapSize.set(1024, 1024); l.shadow.bias = -.0008; l.shadow.normalBias = .03; scene.add(l, l.target); lamps.push(l); }
  torch = new THREE.SpotLight(0xfff3d0, 0, 60, .2, .55, 1.6); torch.position.set(2, 4.2, 17); torch.castShadow = true; torch.shadow.mapSize.set(1024, 1024); torch.shadow.bias = -.0008; spotT = torch.target; scene.add(torch, spotT);
  cam = new THREE.PerspectiveCamera(50, 1080 / 1920, .1, 100);
  // 防犯カメラらしい映り: 広角のゆがみ・白黒・ざらつき・走査線・四隅の暗さ
  rt = new THREE.WebGLRenderTarget(1080, 1920, { type: THREE.HalfFloatType, samples: 4 });
  quad = new THREE.ShaderMaterial({ uniforms: { t: { value: rt.texture }, time: { value: 0 }, gl: { value: 0 }, gain: { value: 1 } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: `
    varying vec2 v; uniform sampler2D t; uniform float time, gl, gain;
    float h(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
    void main(){ vec2 c=v-.5; float r2=dot(c*vec2(.75,1.),c*vec2(.75,1.)); vec2 u=.5+c*(.83+.42*r2);
      float band=step(.82,h(vec2(floor(v.y*26.),floor(time*30.)))); u.x+=gl*band*(h(vec2(floor(v.y*60.),time))-.5)*.16;
      vec3 k=texture2D(t,u).rgb; k+=.35*max(texture2D(t,u+vec2(.004,.002)).rgb-1.,0.); float l=dot(k,vec3(.3,.59,.11))*gain; l=l/(l+.55)*1.42; l=pow(clamp(l,0.,1.),1./2.0);
      float n=h(floor(v*vec2(360.,640.))+fract(time*7.13)*91.7)-.5; l+=n*(.075+gl*.35)*(1.15-l); l*=.94+.06*sin(v.y*1920.*1.0472); l*=1.-1.15*r2; l+=gl*band*.12;
      gl_FragColor=vec4(vec3(l)*vec3(.90,1.,.94),1.); }`, depthTest: false, toneMapped: false });
  qs = new THREE.Scene(); qs.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), quad)); qc = new THREE.Camera();
  $('foot').innerHTML = `CGで作った作り話です。${r.date}時点・Yahoo!ショッピングの値段（送料無料）<br>音声：${r.credit}`;
  $('ssm').innerHTML = `Yahoo!ショッピングの送料無料${r.count}商品を比べた中での最安値<br>${r.date}時点。価格は変わります。`; $('csm').innerHTML = `${r.date}時点。購入前に販売ページで確認してください。<br>音声：${r.credit}`;
};
const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler();
window.render = (t) => {
  const l = [...R.lines].reverse().find((x) => t >= x.start - .1) || R.lines[0], k = l.scene, big = k === 'site' || k === 'cta', m = R.mark;
  const show = (id, v) => { $(id).style.opacity = v ? 1 : 0; };
  show('osd', !big); show('sub', !big && l.sub); show('foot', !big); show('ttl', k === 'hook'); show('site', k === 'site'); show('cta', k === 'cta'); document.body.style.background = '#000';
  document.querySelector('.head').style.color = big ? 'var(--ink)' : '#fff'; // 黄色い画面では黒にして、PRの表記を必ず読めるようにする
  if (big) { const cq = t - S.cta.voice_end + 1.1; document.querySelectorAll('.ask div').forEach((e, i) => { const b = c01((cq - i * .45) / .35); e.style.transform = `translateY(${-26 * Math.sin(b * Math.PI)}px)`; }); return; }
  $('sub').textContent = l.sub;
  const sec = 7 + Math.floor(t), fr = Math.floor(t * 30); $('clk').textContent = `02:14:${String(sec).padStart(2, '0')}`; $('rec').style.opacity = fr % 30 < 18 ? 1 : .15;
  // 値札が裏返る（少しためて、行きすぎて、戻る）
  const flip = (t0) => { const x = (t - t0) / .75; return x <= 0 ? 0 : x >= 1 ? Math.PI : Math.PI * (1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2)); };
  const pre = (t0) => t > t0 - 1 && t < t0 ? Math.sin(t * 55) * .035 * (t - t0 + 1) : 0;
  [m.a, m.b].forEach((t0, i) => { signs[i].rotation.y = flip(t0); signs[i].rotation.z = pre(t0); });
  const w = c01((t - .35) / .95); if (w > 0 && w < 1) { signs[0].rotation.y = -Math.sin(w * Math.PI) * 1.15; signs[0].rotation.z = Math.sin(t * 60) * .03; } // 冒頭でも一度、ひとりでに動く
  // ボトル: 裏返る前にふるえる → 高いほうが端から倒れる → 安いほうは一歩前へ
  slots.flat().forEach(([x, y, z, id], i) => {
    const s = id < 50 ? 0 : 1, n = id % 50, t0 = s ? m.b : m.a, sh = t > t0 - .8 && t < t0 + .5 ? .03 : 0; let rz = Math.sin(t * 47 + n * 2.1) * sh, rx = 0, dx = 0, dy = 0, dz = 0;
    if (!s) { const f = c01((t - m.fall - n * .09) / .42), a = f * f * 1.45 + (f >= 1 ? -.05 * Math.sin(c01((t - m.fall - n * .09 - .42) / .25) * Math.PI) : 0); rx = -a; dy = -1.05 + 1.05 * Math.cos(a) + .33 * Math.sin(a); dz = -Math.sin(a) * .15; }
    else { const h = (t - m.hop - n * .035) / .38, b = c01(h); dy = .5 * Math.sin(b * Math.PI); dz = .0; rz += Math.sin(b * Math.PI) * .06 * (n % 2 ? 1 : -1); }
    E.set(rx, 0, rz); Q.setFromEuler(E); M.compose(V(x + dx, y + dy, z + dz), Q, V(1, 1, 1)); parts.forEach((p) => p.setMatrixAt(i, M));
  });
  parts.forEach((p) => { p.instanceMatrix.needsUpdate = true; });
  // 蛍光灯のちらつき。裏返る瞬間に一度落ちる
  const near = (t0, a, b) => t > t0 - a && t < t0 + b, q = rng(fr * 31 + 7); let li = .97 + q() * .06; if (near(m.flick, 0, .5) || near(.35, .1, .25) || near(m.a, .9, .1) || near(m.b, .9, .1)) li = q() < .45 ? .12 : 1; if (near(m.a, .12, .1) || near(m.b, .12, .1)) li = .05;
  lamps[0].intensity = 90 * li; lamps[1].intensity = 210 * (near(m.b, .9, .1) || near(m.a, .9, .1) ? li : .85 + .15 * li);
  const tx = c01((t - m.torch) / 2.2); torch.intensity = tx > 0 && tx < 1 ? 800 * Math.min(1, Math.sin(tx * Math.PI) * 3) : 0; spotT.position.set(-9 + 18 * ease(tx), 2.2 + Math.sin(t * 5) * .15, 0);
  // カメラは固定。要所だけ機械的に寄る
  const zoom = (a, b) => ease((t - a) / b), z1 = zoom(S.a.start - .1, .5) - zoom(S.b.start - .2, .45), z2 = zoom(S.b.start - .2, .45) - zoom(S.end.start - .1, .5), p = V(4.6, 10.4, 15.6), look = V(0, 2.35, 0);
  look.lerp(V(-1.9, 2.35, .6), z1).lerp(V(1.9, 2.35, .6), z2); cam.fov = 47 - 17 * Math.max(z1, z2); cam.position.copy(p); cam.lookAt(look); cam.rotation.z += .012; cam.updateProjectionMatrix();
  quad.uniforms.time.value = Math.floor(fr / 2) / 15; quad.uniforms.gl.value = near(m.a, .1, .16) || near(m.b, .1, .16) || near(m.fall + 1.4, 0, .12) || t < .15 || near(S.site.start, .28, 1) ? 1 : 0; quad.uniforms.gain.value = 1.0;
  st.gl.setRenderTarget(rt); st.gl.render(st.scene, cam); st.gl.setRenderTarget(null); st.gl.render(qs, qc);
};
