import * as THREE from 'three';
import { metricsOf, normalizeLook } from './character.js';

// Reet and Kushi, best friends. Reet picks the next hangout and walks there on the path graph; Kushi keeps to
// Reet's side the whole way. At a hangout they stop face to face and chat, and when you come close one of them
// cracks up: "huss huss huss". Name tags float over their heads and a dot marks them on the minimap.

const FRIENDS = [
  { name: 'Reet', line: 'huss huss huss 😂', look: { body: 'slim', top: 'hoodie', fit: 'baggy', bag: 'side', hairStyle: 'tied', skin: 1, hair: 0, shirt: 5, pants: 1 } },
  { name: 'Kushi', line: 'HUSS HUSS HUSS 🤣', look: { body: 'average', top: 'shirt', fit: 'straight', bag: 'pack', hairStyle: 'long', skin: 2, hair: 1, shirt: 7, pants: 4, glasses: true } },
];
// Where they like to be, best first. Names are world.places entries; anything the path graph can't reach is skipped.
const HANGOUTS = ['Plaza', 'Pixel Park Food Court', 'Open-Air Theatre', 'Basketball Court', 'Mini Canteen', 'PES FOOD POINT', 'Main Lobby'];
const TAG_FAR = 90, TALK_NEAR = 7, MEET_NEAR = 10;

function label(text, kind) {
  const c = document.createElement('canvas'), x = c.getContext('2d');
  const big = kind === 'bubble', h = big ? 72 : 52, font = `700 ${big ? 34 : 30}px system-ui, sans-serif`;
  x.font = font; const w = Math.ceil(x.measureText(text).width) + (big ? 44 : 36);
  c.width = w; c.height = h + (big ? 16 : 0);
  x.font = font; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.fillStyle = big ? 'rgba(255,255,255,0.96)' : 'rgba(20,22,28,0.72)';
  x.beginPath(); x.roundRect(2, 2, w - 4, h - 4, h / 2 - 2); x.fill();
  if (big) { x.beginPath(); x.moveTo(w / 2 - 10, h - 3); x.lineTo(w / 2, h + 13); x.lineTo(w / 2 + 10, h - 3); x.fill(); }
  x.fillStyle = big ? '#1c1d22' : kind === 'Reet' ? '#ffd27a' : '#e7b8ff';
  x.fillText(text, w / 2, h / 2 + 1);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, sizeAttenuation: false, toneMapped: false, fog: false }));
  const H = big ? 0.06 : 0.032; s.scale.set(H * c.width / c.height, H, 1);
  s.center.set(0.5, 0); s.renderOrder = 10; s.visible = false;
  return s;
}

export class Besties {
  /** spawn(o) makes one student in the crowd list (o is like Crowd#npc's options) and returns it. */
  constructor(crowd, scene, world, spawn) {
    this.crowd = crowd; this.onMeet = null; this.met = false;
    const nodes = crowd.nodes;
    const nearest = (x, z) => { let b = -1, bd = Infinity; nodes.forEach(([nx, nz], i) => { const d = (nx - x) ** 2 + (nz - z) ** 2; if (d < bd) { bd = d; b = i; } }); return [b, Math.sqrt(bd)]; };
    this.spots = [];
    for (const name of HANGOUTS) {
      const pl = (world.places ?? []).find(p => p.name === name); if (!pl) continue;
      const cx = pl.pts.reduce((s, p) => s + p[0], 0) / pl.pts.length, cz = pl.pts.reduce((s, p) => s + p[1], 0) / pl.pts.length;
      const [node, d] = nearest(cx, cz);
      if (node >= 0 && d < 30 && !this.spots.some(s => s.node === node)) this.spots.push({ name, node });
    }
    if (!this.spots.length) { this.list = []; return; }
    // They start hanging out near the spawn point, so a new player meets them within a few steps.
    const s = world.spawn ?? { x: 0, z: 0 };
    const [start] = nearest(s.x + 4, s.z + 8);
    const [x, z] = nodes[start];
    this.here = -1;
    const lead = spawn({ mode: 'walk', x, z, node: start, facing: 0, base: 1.2 });
    const pal = spawn({ mode: 'follow', x: x + 1.1, z, facing: 0, base: 1.2 });
    this.list = [lead, pal];
    FRIENDS.forEach((f, i) => {
      const p = this.list[i];
      p.look = normalizeLook(f.look); p.met = metricsOf(p.look); p.jitter = 1; p.bestie = f.name;
    });
    lead.wait = 25; lead.hang = true; lead.hangDir = 0; pal.facing = -Math.PI / 2; lead.facing = Math.PI / 2;
    lead.dest = () => { let k; do k = (crowd.rnd() * this.spots.length) | 0; while (this.spots.length > 1 && k === this.here); this.here = k; return this.spots[k].node; };
    lead.onArrive = () => { lead.wait = 18 + crowd.rnd() * 22; lead.hang = true; lead.hangDir = lead.facing; };
    lead.pace = () => (this.gap > 2.5 ? 0.4 : 1);
    this.lead = lead; this.pal = pal; this.gap = 0; this.lostT = 0;
    this.talkT = 0; this.who = 0; this.chatT = 3; this.burstT = 0;
    if (typeof document !== 'undefined') {
      this.tags = FRIENDS.map(f => label(f.name, f.name));
      this.bubbles = FRIENDS.map(f => label(f.line, 'bubble'));
      scene.add(...this.tags, ...this.bubbles);
    }
  }
  /** Where Kushi wants to stand: at Reet's side, a little further apart when they stop to talk. */
  #slot() {
    const L = this.lead, f = L.hang && L.wait > 0 ? L.hangDir : L.facing, side = L.hang && L.wait > 0 ? 1.1 : 0.78;
    return [L.x + Math.cos(f) * side, L.z - Math.sin(f) * side];
  }
  /** Kushi's step, called by the crowd in place of the usual walk. */
  follow(p, dt) {
    const c = this.crowd, L = this.lead;
    if (L.down) { p.speed = Math.max(0, p.speed - dt * 3); return; }
    const [tx, tz] = this.#slot();
    const ex = tx - p.x, ez = tz - p.z, d = Math.hypot(ex, ez);
    this.gap = d;
    this.lostT = d > 12 ? this.lostT + dt : 0;
    if (d > 35 || this.lostT > 4) { p.x = tx; p.z = tz; p.y = c.groundAt(tx, tz, L.y + 0.5); p.speed = 0; this.lostT = 0; return; }
    const want = d < 0.25 ? 0 : Math.min(2.6, L.speed + (d - 0.2) * 1.6);
    p.speed += (want - p.speed) * Math.min(1, dt * 5);
    const talking = L.hang && L.wait > 0;
    const wantF = p.speed > 0.2 ? Math.atan2(ex, ez) : talking ? Math.atan2(L.x - p.x, L.z - p.z) : L.facing;
    let df = wantF - p.facing; df = Math.atan2(Math.sin(df), Math.cos(df)); p.facing += df * Math.min(1, dt * 6);
    if (p.speed < 0.05) { p.sway += dt; return; }
    const ox = p.x, oz = p.z, k = Math.min(1, (p.speed * dt) / (d || 1));
    p.x += ex * k; p.z += ez * k;
    c.spatial.collide(p, 0.26, p.y + 0.45, p.y + 1.7);
    const g = c.groundAt(p.x, p.z, p.y);
    if (g < p.y - 0.6) { p.x = ox; p.z = oz; } else p.y = g;
    p.phase += (p.speed * dt / 1.4) * Math.PI;
  }
  /** The player waved: both of them wave back and laugh, from a bit further away than other students. */
  greet(x, z) {
    if (!this.lead || this.lead.asleep) return 0;
    let n = 0;
    for (const p of this.list) {
      const d = Math.hypot(p.x - x, p.z - z);
      if (p.down || d > 15) continue;
      if (!(this.lead.wait > 0) && p === this.lead) this.lead.wait = 2;
      p.facing = Math.atan2(x - p.x, z - p.z);
      p.waveMax = p.waveT = 1.5 + d * 0.03; n++;
    }
    if (n) this.burstT = 3.5;
    return n;
  }
  /** Facing, chatter, name tags and the speech bubble. me is the player's position (null on the title screen). */
  update(dt, cam, me) {
    if (!this.lead) return;
    const L = this.lead, P = this.pal;
    if (L.hang && !(L.wait > 0)) L.hang = false;
    // Face each other while they chat, with a hand gesture now and then.
    if (L.hang && L.wait > 0 && this.gap < 0.6 && !L.down && !P.down) {
      const at = Math.atan2(P.x - L.x, P.z - L.z);
      let df = at - L.facing; df = Math.atan2(Math.sin(df), Math.cos(df)); L.facing += df * Math.min(1, dt * 4);
      if ((this.chatT -= dt) <= 0) {
        this.chatT = 3 + this.crowd.rnd() * 5;
        const who = this.list[(this.crowd.rnd() * 2) | 0]; if (!(who.waveT > 0)) who.waveMax = who.waveT = 0.9;
      }
    }
    // Close by: one of them laughs, then the other.
    const near = me && Math.min(...this.list.map(p => Math.hypot(p.x - me.x, p.z - me.z) + (Math.abs(p.y - me.y) > 3 ? 99 : 0)));
    if (near != null && near < MEET_NEAR && !this.met) { this.met = true; this.onMeet?.(); }
    if (this.burstT > 0) this.burstT -= dt;
    const talk = (near != null && near < TALK_NEAR) || this.burstT > 0;
    if (talk) { if ((this.talkT -= dt) <= 0) { this.talkT = 1.8; this.who ^= 1; } } else this.talkT = 0;
    if (!this.tags) return;
    for (let i = 0; i < 2; i++) {
      const p = this.list[i], tag = this.tags[i], bub = this.bubbles[i];
      const d = Math.hypot(p.x - cam.x, p.z - cam.z), show = !p.down && !p.asleep && d < TAG_FAR;
      const top = p.y + (p.met.hipY + p.met.head + 0.32) * p.jitter;
      tag.visible = show; tag.position.set(p.x, top, p.z);
      bub.visible = show && talk && this.who === i; bub.position.set(p.x, top + 0.38, p.z);
    }
  }
}
