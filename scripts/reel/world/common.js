// 立体の動画で共通に使う部品（D77）。商品はどれも自作の形で、実在の商品やロゴに似せない。
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
export { THREE };
export const c01 = (x) => Math.max(0, Math.min(1, x)), ease = (x) => { x = c01(x); return x * x * (3 - 2 * x); }, out = (x) => 1 - Math.pow(1 - c01(x), 4);
export const yen = (n) => n.toLocaleString('ja-JP'), $ = (i) => document.getElementById(i);
export const rng = (s) => () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };

export function stage(canvas, w, h, { exposure = 1, env = .5 } = {}) {
  const gl = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  gl.setPixelRatio(1); gl.setSize(w, h, false);
  gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFShadowMap;
  gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = exposure;
  const scene = new THREE.Scene(), pm = new THREE.PMREMGenerator(gl);
  scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = env;
  return { gl, scene };
}

// 文字の入った板の絵。draw(ctx, w, h)
export function tex(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

// ペットボトル（高さ2.1、半径0.33。1 = 10cm）。原点は中心
const P = (a) => a.map(([r, y]) => new THREE.Vector2(r, y));
export const BOTTLE = { r: .33, h: 2.1 };
export function bottleParts(label) {
  const shell = new THREE.LatheGeometry(P([[0, -1.05], [.2, -1.05], [.31, -1.01], [.33, -.92], [.33, -.5], [.31, -.46], [.31, -.42], [.33, -.38], [.33, .28], [.31, .32], [.31, .36], [.33, .4], [.32, .52], [.24, .72], [.15, .86], [.13, .9], [.13, .96]]), 28);
  const water = new THREE.LatheGeometry(P([[0, -1.01], [.28, -1.0], [.305, -.9], [.305, .4], [.29, .5], [.22, .68], [0, .7]]), 24);
  const band = new THREE.CylinderGeometry(.336, .336, .62, 32, 1, true); band.translate(0, -.05, 0);
  const cap = new THREE.CylinderGeometry(.155, .155, .17, 24); cap.translate(0, .985, 0);
  return [
    [water, new THREE.MeshPhysicalMaterial({ color: 0x7cc6e6, roughness: .08, transparent: true, opacity: .7, envMapIntensity: 1.2 }), 1],
    [band, new THREE.MeshPhysicalMaterial({ map: label, roughness: .35, clearcoat: .5, side: THREE.DoubleSide }), 0],
    [cap, new THREE.MeshPhysicalMaterial({ color: 0x0f7a56, roughness: .4, clearcoat: .3 }), 0],
    [shell, new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: .04, transparent: true, opacity: .3, depthWrite: false, envMapIntensity: 2.2, clearcoat: 1 }), 2],
  ];
}
export const labelTex = (name) => tex(1024, 320, (g, w, h) => {
  g.fillStyle = '#f7f7f2'; g.fillRect(0, 0, w, h); g.fillStyle = '#0f7a56'; g.fillRect(0, 0, w, 46); g.fillRect(0, h - 46, w, 46);
  g.fillStyle = '#17201c'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '900 104px "Noto Sans CJK JP"';
  for (const x of [w * .25, w * .75]) g.fillText(name, x, h / 2, w * .42);
});
