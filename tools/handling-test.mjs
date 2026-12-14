// Handling checks without a browser: the game's own Garage and Vehicle stepping on flat ground with one wall at
// z = 120, driven by the same input the keyboard and gamepad produce (see src/physics/handling.js).
// Usage: node tools/handling-test.mjs   (exits 1 if any check fails)
import { Garage, Vehicle, MODELS } from '../src/vehicles.js';
import * as THREE from 'three';
const wall = { x0: -50, x1: 50, z0: 120, z1: 121 };
const spatial = {
  groundAt: () => 0, slopeAt: () => null, gripAt: () => 1,
  cw: { add: () => ({}), remove() {} },
  collide(pos, r, y0, y1, id, N) {
    const cz = Math.min(Math.max(pos.z, wall.z0), wall.z1), cx = Math.min(Math.max(pos.x, wall.x0), wall.x1);
    const dx = pos.x - cx, dz = pos.z - cz, d = Math.hypot(dx, dz);
    if (d >= r) return 0;
    const pen = r - d, nx = d ? dx / d : 0, nz = d ? dz / d : -1;
    pos.x += nx * pen; pos.z += nz * pen; return pen;
  },
};
const g = new Garage(new THREE.Scene(), { vehicles: [] }, spatial);
const make = (key, z = 0, h = 0) => { const v = new Vehicle(key, '#c33', 0, z, h, 0); v.id = key; v.ridden = true; v.grounded = true; g.live.push(v); return v; };
const go = (v, secs, inp, probe) => { for (let t = 0; t < secs; t += 1 / 60) { g.drive(v, 1 / 60, typeof inp === 'function' ? inp(t) : inp); probe?.(v, t); if (v.crash) return v.crashWhy; } return null; };
const out = [];
const ok = (name, pass, info) => { out.push(`${pass ? 'PASS' : 'FAIL'} ${name} ${info}`); };
const keys = Object.keys(MODELS);
// 1 every model drives forward without NaN and reaches a sane speed
for (const k of keys) { const v = make(k, -400); const why = go(v, 6, { thr: 1 }); ok(`drive ${k}`, Number.isFinite(v.x + v.z) && v.v > 3 && !why, `${(v.v * 3.6).toFixed(0)} km/h ${why ?? ''}`); }
// 2 bike leans right on D
{ const v = make('duke', -400); go(v, 4, { thr: 1, boost: true }); go(v, 0.6, { thr: 0.5, steer: 1 }); ok('bike leans right', v.lean > 0.15, `lean ${v.lean.toFixed(2)}`); }
// 3 wheelie lifts and holds, stoppie lifts and drops
{ const v = make('duke', -400); go(v, 1.2, { thr: 0.35 }); let mx = 0; const why = go(v, 2, { thr: 1, lean: -1 }, v => (mx = Math.max(mx, v.wh))); ok('wheelie', mx > 0.2 && !why, `max ${mx.toFixed(2)} ${why ?? ''}`); }
{ const v = make('duke', -400); go(v, 4, { thr: 1 }); let mn = 0; const why = go(v, 8, { brk: 1, lean: 1 }, v => (mn = Math.min(mn, v.wh))); ok('stoppie', mn < -0.12 && !why && Math.abs(v.wh) < 0.05, `min ${mn.toFixed(2)} end ${v.wh.toFixed(2)} ${why ?? ''}`); }
{ const v = make('duke', -400); go(v, 4, { thr: 1 }); let mn = 0; go(v, 4, { brk: 1 }, v => (mn = Math.min(mn, v.wh))); ok('plain brake no stoppie', mn > -0.03 && v.v < 0.5, `min ${mn.toFixed(2)} v ${v.v.toFixed(2)}`); }
// 4 car into the wall at speed crashes / stops; car handbrake turn
{ const v = make('hatch', 0); let mi = 0; go(v, 9, { thr: 1 }, v => (mi = Math.max(mi, v.impact))); ok('car stops at wall', v.z < 121 && Math.abs(v.v) < 3, `z ${v.z.toFixed(1)} v ${v.v.toFixed(1)} impact ${mi.toFixed(2)}`); }
{ const v = make('hatch', -400); go(v, 4, { thr: 1 }); const h0 = v.heading; go(v, 1, { steer: 1, rear: 1 }); const dh = v.heading - h0; ok('handbrake turn', dh < -0.8, `dh ${dh.toFixed(2)}`); }
{ const v = make('hatch', -400); go(v, 2, { brk: 1 }); ok('reverse from stop', v.v < -1 && v.gear < 0, `v ${v.v.toFixed(1)} gear ${v.gear}`); }
{ const v = make('suv', -400); go(v, 8, { thr: 1 }); ok('gears shift', v.gear >= 3, `gear ${v.gear} rpm ${v.rpm | 0}`); }
// 5 bike crash into wall
{ const v = make('duke', 0); let mi = 0; const why = go(v, 9, { thr: 1 }, v => (mi = Math.max(mi, v.impact))); ok('bike crash at wall', !!why, `${why} z ${v.z.toFixed(1)} impact ${mi.toFixed(2)}`); }
console.log(out.join('\n'));
const failed = out.filter(l => l.startsWith('FAIL')).length;
console.log(failed ? `${failed} of ${out.length} handling checks failed` : `all ${out.length} handling checks passed`);
process.exit(failed ? 1 : 0);
