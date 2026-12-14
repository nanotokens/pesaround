import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ENV } from '../env.js';
import { readKit } from './town.js';

// Ground cover around the camera: grass tufts, lantana scrub, rocks and reeds made in Blender
// (tools/blender/ground.py -> public/models/ground.glb), scattered by the mapped land cover. Points are sampled on
// a jittered 1 m grid per 25 m cell (cached), and skip roads, paving, courts, water and buildings. Each part is one
// InstancedMesh refilled when the camera crosses a cell, so the whole layer costs six draw calls; instances shrink
// away toward the edge of the radius instead of popping.

const CELL = 25, RADIUS = 115, FADE = 35;
const PARTS = ['grassDry', 'grassGreen', 'shrub', 'rockRed', 'rockGrey', 'reeds'];
// Chance per square metre of each part, by land cover. 'open' is ground no area covers (dry grass over red earth).
const DENSITY = {
  open: { grassDry: 0.12, grassGreen: 0.02, shrub: 0.004, rockRed: 0.003, rockGrey: 0.001 },
  scrub: { grassDry: 0.2, grassGreen: 0.02, shrub: 0.03, rockRed: 0.006, rockGrey: 0.003 },
  bare: { grassDry: 0.04, rockRed: 0.01, rockGrey: 0.004 },
  spoil: { grassDry: 0.03, rockRed: 0.015, rockGrey: 0.01 },
  grass: { grassDry: 0.03, grassGreen: 0.2 },
  field: { grassDry: 0.01, grassGreen: 0.06 },
  farm: { grassDry: 0.05, grassGreen: 0.2, shrub: 0.004 },
  wood: { grassDry: 0.08, grassGreen: 0.08, shrub: 0.025, rockGrey: 0.002 },
  wetland: { grassGreen: 0.15, reeds: 0.05, shrub: 0.004 },
  urban: { grassDry: 0.025, rockRed: 0.001 },
};
const NONE = new Set(['water', 'pool', 'court', 'bball', 'pave', 'parking', 'plaza']);
const MAX = { grassDry: 7000, grassGreen: 5000, shrub: 1200, rockRed: 600, rockGrey: 500, reeds: 1500 };

const inside = (x, z, pts) => { let c = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) { const [xi, zi] = pts[i], [xj, zj] = pts[j]; if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c; } return c; };

/** Polygons bucketed into 25 m cells, so a point test only looks at the few that can contain it. */
function polyIndex(polys) {
  const cells = new Map();
  polys.forEach((p, i) => {
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (const [x, z] of p.pts) { x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z); }
    for (let gx = Math.floor(x0 / CELL); gx <= Math.floor(x1 / CELL); gx++) for (let gz = Math.floor(z0 / CELL); gz <= Math.floor(z1 / CELL); gz++) {
      const k = gx * 100003 + gz; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(i);
    }
  });
  return { cells, polys };
}

/** Road segments in 25 m cells; near(x, z) is true on a road or its shoulder. */
function roadIndex(roads) {
  const cells = new Map();
  for (const r of roads) for (let i = 1; i < r.pts.length; i++) {
    const a = r.pts[i - 1], b = r.pts[i], pad = r.w / 2 + 2;
    for (let gx = Math.floor((Math.min(a[0], b[0]) - pad) / CELL); gx <= Math.floor((Math.max(a[0], b[0]) + pad) / CELL); gx++)
      for (let gz = Math.floor((Math.min(a[1], b[1]) - pad) / CELL); gz <= Math.floor((Math.max(a[1], b[1]) + pad) / CELL); gz++) {
        const k = gx * 100003 + gz; if (!cells.has(k)) cells.set(k, []); cells.get(k).push([a, b, r.w / 2 + (r.kind === 'footway' || r.kind === 'path' ? 0.4 : 1.2)]);
      }
  }
  return (x, z) => {
    for (const [a, b, hw] of cells.get(Math.floor(x / CELL) * 100003 + Math.floor(z / CELL)) ?? []) {
      const dx = b[0] - a[0], dz = b[1] - a[1], l2 = dx * dx + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / l2));
      if (Math.hypot(x - a[0] - dx * t, z - a[1] - dz * t) < hw) return true;
    }
    return false;
  };
}

function coverMaterial(sway) {
  const m = new THREE.MeshLambertMaterial({ vertexColors: true, side: sway ? THREE.DoubleSide : THREE.FrontSide });
  m.customProgramCacheKey = () => `cover${sway}`;
  m.onBeforeCompile = sh => {
    sh.uniforms.uTime = ENV.uTime;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec3 base = instanceMatrix[3].xyz;
        float fade = 1.0 - smoothstep(${(RADIUS - FADE).toFixed(1)}, ${RADIUS.toFixed(1)}, distance(base.xz, cameraPosition.xz));
        transformed *= fade;
        ${sway ? `float s = max(position.y, 0.0) * 0.12;
        transformed.x += sin(uTime * 1.7 + base.x * 0.31 + base.z * 0.17) * s;
        transformed.z += cos(uTime * 1.3 + base.z * 0.29) * s * 0.7;` : ''}`);
    // Blades are drawn from both sides but keep their upward normal on the back face too, so none turn black.
    if (sway) sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>',
      THREE.ShaderChunk.normal_fragment_begin.replace('normal *= faceDirection;', ''));
  };
  return m;
}

export function buildCover(world, heightAt) {
  const group = new THREE.Group(); group.name = 'cover';
  const areas = (world.areas ?? []).map(a => ({ kind: a.kind, pts: a.pts, area: Math.abs(a.pts.reduce((s, p, i, P) => s + P[(i + P.length - 1) % P.length][0] * p[1] - p[0] * P[(i + P.length - 1) % P.length][1], 0) / 2) }));
  areas.sort((a, b) => a.area - b.area);           // the smallest area containing a point decides its cover
  const A = polyIndex(areas);
  const B = polyIndex(world.buildings);
  const P = polyIndex((world.features?.prims ?? []).filter(p => p[0] === 'p').map(p => ({ pts: p[1] })));
  const onRoad = roadIndex((world.roads ?? []).filter(r => r.kind !== 'motorway'));
  const hit = (I, x, z) => (I.cells.get(Math.floor(x / CELL) * 100003 + Math.floor(z / CELL)) ?? []).find(i => inside(x, z, I.polys[i].pts));
  const [bx0, bz0, bx1, bz1] = world.bounds;

  const cache = new Map();
  /** Instances in one cell: per part, a flat list of [x, y, z, yaw, scale, tint]. */
  function cell(gx, gz) {
    const key = gx * 100003 + gz;
    if (cache.has(key)) return cache.get(key);
    const out = {}; for (const n of PARTS) out[n] = [];
    let s = (key * 2654435761) >>> 0 || 1; const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < CELL; i++) for (let j = 0; j < CELL; j++) {
      const x = gx * CELL + i + rnd(), z = gz * CELL + j + rnd();
      const roll = rnd();
      if (x < bx0 || x > bx1 || z < bz0 || z > bz1) continue;
      const ai = hit(A, x, z), kind = ai === undefined ? 'open' : areas[ai].kind;
      if (NONE.has(kind)) continue;
      const d = DENSITY[kind] ?? DENSITY.open;
      // Clumping: low-frequency noise thins cover in patches so it doesn't read as an even carpet.
      const clump = 0.35 + 0.65 * Math.max(0, Math.sin(x * 0.11 + Math.sin(z * 0.07) * 2) * Math.cos(z * 0.09 + x * 0.03) + 0.4);
      let acc = 0, part = null;
      for (const n in d) { acc += d[n] * (n === 'rockRed' || n === 'rockGrey' ? 1 : clump); if (roll < acc) { part = n; break; } }
      if (!part || onRoad(x, z) || hit(B, x, z) !== undefined || hit(P, x, z) !== undefined) continue;
      out[part].push(x, heightAt(x, z), z, rnd() * Math.PI * 2, 0.7 + rnd() * 0.6, 0.85 + rnd() * 0.3);
    }
    cache.set(key, out);
    return out;
  }

  let meshes = null, lastKey = null;
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), pos = new THREE.Vector3(), scl = new THREE.Vector3(), col = new THREE.Color();
  function refill(cx, cz) {
    const gx0 = Math.floor((cx - RADIUS) / CELL), gx1 = Math.floor((cx + RADIUS) / CELL), gz0 = Math.floor((cz - RADIUS) / CELL), gz1 = Math.floor((cz + RADIUS) / CELL);
    const count = {}; for (const n of PARTS) count[n] = 0;
    const near = [];
    for (let gx = gx0; gx <= gx1; gx++) for (let gz = gz0; gz <= gz1; gz++) {
      const d = Math.hypot((gx + 0.5) * CELL - cx, (gz + 0.5) * CELL - cz);
      if (d <= RADIUS + CELL * 0.71) near.push([d, gx, gz]);
    }
    near.sort((a, b) => a[0] - b[0]);            // nearest first, so a full budget drops the far edge
    for (const [, gx, gz] of near) {
      const c = cell(gx, gz);
      for (const n of PARTS) {
        const mesh = meshes[n], L = c[n];
        if (!mesh) continue;
        for (let i = 0; i < L.length && count[n] < MAX[n]; i += 6) {
          q.setFromAxisAngle(up, L[i + 3]); pos.set(L[i], L[i + 1], L[i + 2]); scl.setScalar(L[i + 4]);
          mesh.setMatrixAt(count[n], m4.compose(pos, q, scl));
          mesh.setColorAt(count[n], col.setScalar(L[i + 5]));
          count[n]++;
        }
      }
    }
    for (const n of PARTS) {
      const mesh = meshes[n]; if (!mesh) continue;
      mesh.count = count[n]; mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    }
  }

  new GLTFLoader().loadAsync(`${import.meta.env.BASE_URL}models/ground.glb`).then(g => {
    const kit = readKit(g.scene), soft = coverMaterial(true), hard = coverMaterial(false);
    meshes = {};
    for (const n of PARTS) {
      const k = kit[n]; if (!k) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(k.pos, 3));
      geo.setAttribute('normal', new THREE.Float32BufferAttribute(k.nrm, 3));
      geo.setAttribute('color', new THREE.Float32BufferAttribute(k.col, 3));
      const blades = n.startsWith('grass') || n === 'reeds';
      if (blades) {
        // Grass lit like the ground it grows from: normals point up, so tufts don't flicker light and dark.
        const nr = geo.attributes.normal; for (let i = 0; i < nr.count; i++) nr.setXYZ(i, 0, 1, 0);
      }
      const mesh = new THREE.InstancedMesh(geo, blades ? soft : hard, MAX[n]);
      mesh.setColorAt(0, col.setScalar(1));
      mesh.count = 0; mesh.frustumCulled = false; mesh.receiveShadow = true; mesh.castShadow = n === 'shrub';
      mesh.name = `cover-${n}`;
      group.add(mesh); meshes[n] = mesh;
    }
    lastKey = null;
  }, err => console.warn('ground kit:', err?.message ?? err));

  /** Call every frame with the camera position; refills only when the camera enters another cell. */
  group.userData.update = p => {
    if (!meshes) return;
    const key = `${Math.floor(p.x / CELL)},${Math.floor(p.z / CELL)}`;
    if (key === lastKey) return;
    lastKey = key; refill(p.x, p.z);
  };
  return group;
}
