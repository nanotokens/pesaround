// Local survey frames. The main block is built on a grid turned about 8 degrees from north, so it is far
// easier to author (and check against imagery) in that grid: u along the wings, v across them, metres.
// Anything in campus.json tagged `frame: "<name>"` is written in those local coordinates; this turns it into
// world x,z before the rest of the bake sees it.
import { r2 } from './geo.mjs';

export function applyFrames(c) {
  const defs = c.frames ?? {};
  const F = {};
  for (const [name, d] of Object.entries(defs)) {
    const ang = (d.rot * Math.PI) / 180;
    F[name] = { o: d.origin, ang, deg: d.rot, c: Math.cos(ang), s: Math.sin(ang) };
  }
  const get = name => { const f = F[name]; if (!f) throw new Error(`campus: unknown frame ${name}`); return f; };
  const W = (f, [u, v]) => [r2(f.o[0] + u * f.c - v * f.s), r2(f.o[1] + u * f.s + v * f.c)];
  const arc = (f, a) => ({ ...a, c: W(f, a.c), a0: a.a0 + f.deg, a1: a.a1 + f.deg });
  const pts = (f, p) => p.map(q => W(f, q));
  const take = o => { const f = o.frame && get(o.frame); delete o.frame; return f; };

  const byBuilding = {};
  for (const b of c.buildings ?? []) {
    const f = take(b); if (!f) continue;
    byBuilding[b.id] = f;
    if (b.pts) b.pts = pts(f, b.pts);
    if (b.arc) b.arc = arc(f, b.arc);
  }
  // Interiors follow their building's frame. Corridors along the frame's u ("x") or v ("z") axis keep
  // corridorAt in frame units: v for "x", u for "z".
  for (const i of c.interiors ?? []) {
    const f = byBuilding[i.building]; if (!f) continue;
    i.frame = { o: f.o, ang: f.ang };
    if (i.well) i.well = W(f, i.well);
    if (i.doors) i.doors = i.doors.map(d => (Array.isArray(d) ? [...W(f, [d[0], d[1]]), d[2]] : d));
  }
  const each = (list, fn) => { for (const o of list ?? []) { const f = take(o); if (f) fn(o, f); } };
  const one = (o, fn) => { if (o) { const f = take(o); if (f) fn(o, f); } };
  one(c.amphitheatre, (a, f) => Object.assign(a, arc(f, a)));
  one(c.stage, (s, f) => { s.pts = pts(f, s.pts); });
  one(c.pool, (p, f) => { p.pts = pts(f, p.pts); });
  each(c.paving, (p, f) => { if (p.pts) p.pts = pts(f, p.pts); if (p.star) p.star = { ...p.star, c: W(f, p.star.c), rot: (p.star.rot ?? 0) + f.deg }; });
  each(c.places, (p, f) => { if (p.pts) p.pts = pts(f, p.pts); if (p.arc) p.arc = arc(f, p.arc); });
  each(c.clear, (p, f) => { p.pts = pts(f, p.pts); });
  each(c.crowds, (g, f) => { g.c = W(f, g.c); });
  each(c.sails, (s, f) => { s.c = W(f, s.c); });
  each(c.fountains, (o, f) => { o.c = W(f, o.c); });
  each(c.signs, (s, f) => { [s.x, s.z] = W(f, [s.x, s.z]); s.rot = r2((s.rot ?? 0) - f.ang); });
  return c;
}
