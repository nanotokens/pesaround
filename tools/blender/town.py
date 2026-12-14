"""The building kit for the streets around campus, modelled in Blender (bpy 5.x as a Python module).

    python3 tools/blender/town.py            # writes public/models/town.glb

Electronic City's houses, shops and apartment blocks share a handful of parts that give them their look in
street-level and satellite photos (2025-26): concrete sunshades (chajjas) over every window, balconies with
solid parapets, a stair room (mumty) on the terrace, black Sintex-style water tanks on top of it, solar water
heaters, satellite dishes, rooftop air-conditioner units, and pitched sheet-metal roofs on workshops and sheds.
src/world/town.js places these parts on every building that is not part of the campus, using the windows the
facade shader draws so each sunshade sits over a window.

Frame of every part, after export: x along the wall, +z out of the wall (or the part's front), y up, origin at
its anchor (the wall face for sunshades and balconies, the middle of the footprint at roof level for the rest).
Materials named 'paint' take the building's own colour, 'tint' the part's own (tank colour, balcony colour);
everything else keeps the colour of its material.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import bpy, bmesh
from props import reset, mat, box, cyl, join, export, obj_from_bm

WHITE = (1, 1, 1)


def lathe(name, prof, seg, material, loc=(0, 0, 0)):
    """Solid of revolution around Z from a (radius, height) profile, bottom to top; capped at both ends."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), h)) for a in (2 * math.pi * i / seg for i in range(seg))] for r, h in prof]
    for lo, hi in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((lo[i], lo[(i + 1) % seg], hi[(i + 1) % seg], hi[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm, material); ob.location = loc
    return ob


def extrude_profile(name, prof, x0, x1, material):
    """A profile in the (out, up) plane, i.e. Blender (-Y, Z), extruded along X from x0 to x1."""
    bm = bmesh.new()
    a = [bm.verts.new((x0, -o, u)) for o, u in prof]
    b = [bm.verts.new((x1, -o, u)) for o, u in prof]
    n = len(prof)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(a); bm.faces.new(b[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material)


def flat(ob):
    for p in ob.data.polygons: p.use_smooth = False
    return ob


def build():
    reset()
    paint = mat('paint', WHITE, 0.85)
    tint = mat('tint', WHITE, 0.6)
    concrete = mat('concrete', (0.62, 0.6, 0.57), 0.9)
    slab = mat('slab', (0.56, 0.54, 0.51), 0.9)
    door = mat('door', (0.33, 0.25, 0.18), 0.7)
    steel = mat('steel', (0.55, 0.57, 0.6), 0.4, 0.7)
    dark = mat('dark', (0.13, 0.14, 0.15), 0.6)
    tubes = mat('tubes', (0.1, 0.12, 0.18), 0.25, 0.2)

    # Sunshade: a cantilevered slab 1.9 m wide and 0.55 m deep, thicker at the wall, with a drip lip at the front.
    join('chajja', [flat(extrude_profile('c', [(0, 0), (0.55, 0), (0.55, 0.06), (0.5, 0.06), (0, 0.11)], -0.95, 0.95, paint))])

    # Balcony: floor slab, a 0.95 m solid parapet on three sides with a coping, and a steel rail above it.
    bal = [box('floor', (3.1, 1.25, 0.16), (0, -0.625, -0.08), slab)]
    par = [box('front', (3.1, 0.1, 0.95), (0, -1.2, 0.475), tint),
           box('left', (0.1, 1.2, 0.95), (-1.5, -0.6, 0.475), tint),
           box('right', (0.1, 1.2, 0.95), (1.5, -0.6, 0.475), tint)]
    cope = [box('cf', (3.16, 0.16, 0.05), (0, -1.2, 0.975), concrete),
            box('cl', (0.16, 1.2, 0.05), (-1.5, -0.6, 0.975), concrete),
            box('cr', (0.16, 1.2, 0.05), (1.5, -0.6, 0.975), concrete)]
    rail = [box('rf', (3.0, 0.04, 0.04), (0, -1.2, 1.15), steel)] + [box(f'p{i}', (0.04, 0.04, 0.18), (x, -1.2, 1.06), steel) for i, x in enumerate((-1.45, 0, 1.45))]
    join('balconySlab', bal); join('balconyTint', par); join('balconyTrim', cope + rail)

    # Stair room on the terrace: 3.0 x 3.4 x 2.7 m, an overhanging roof slab, a door and a small ventilator.
    join('stairPaint', [box('walls', (3.0, 3.4, 2.7), (0, 0, 1.35), paint)])
    join('stairSlab', [box('roof', (3.4, 3.8, 0.12), (0, 0, 2.76), slab), box('sill', (1.2, 0.1, 0.06), (0, -1.75, 2.12), concrete)])
    join('stairDoor', [box('door', (0.9, 0.04, 2.05), (0, -1.71, 1.025), door), box('vent', (0.6, 0.04, 0.35), (0.9, -1.71, 2.2), dark)])

    # Water tank (Sintex-style, about 1000 litres): ribbed body, domed lid with a cap, on a low concrete plinth.
    r = 0.55
    prof = [(r, 0.0), (r, 0.18), (r + 0.03, 0.22), (r, 0.26), (r, 0.58), (r + 0.03, 0.62), (r, 0.66), (r, 0.98), (r + 0.03, 1.02),
            (r, 1.06), (r * 0.92, 1.18), (r * 0.62, 1.3), (0.16, 1.34), (0.16, 1.4), (0.0, 1.41)]
    join('tankTint', [lathe('tank', prof, 12, tint, (0, 0, 0.2))])
    join('tankBase', [box('plinth', (1.3, 1.3, 0.2), (0, 0, 0.1), concrete), cyl('pipe', 0.03, 0.03, 0.6, (0.45, -0.45, 0.4), steel, 5)])

    # Solar water heater: a tilted rack of evacuated tubes under a white storage drum, on a steel frame.
    tilt = math.radians(30)
    heater = [box('panel', (1.8, 1.4, 0.06), (0, 0.0, 0.62), tubes, (tilt, 0, 0))]
    drum = cyl('drum', 0.24, 0.24, 1.9, (0, 0.75, 1.08), mat('drum', (0.9, 0.9, 0.88), 0.4), 10, (0, math.radians(90), 0))
    legs = [box(f'leg{i}', (0.04, 0.04, h), (x, y, h / 2), steel) for i, (x, y, h) in enumerate(((-0.85, -0.55, 0.3), (0.85, -0.55, 0.3), (-0.85, 0.65, 0.95), (0.85, 0.65, 0.95)))]
    join('heaterTubes', heater); join('heaterDrum', [drum]); join('heaterFrame', legs)

    # Satellite TV dish on a short pole.
    dish = lathe('dish', [(0.0, 0.0), (0.18, 0.02), (0.32, 0.08), (0.33, 0.1), (0.0, 0.03)], 10, mat('dishWhite', (0.88, 0.88, 0.86), 0.5))
    dish.rotation_euler = (math.radians(60), 0, 0); dish.location = (0, -0.05, 0.85)
    join('dish', [dish, cyl('pole', 0.025, 0.025, 0.9, (0, 0.1, 0.45), steel, 5), box('lnb', (0.03, 0.35, 0.03), (0, -0.3, 1.0), steel, (math.radians(-30), 0, 0))])

    # Air-conditioner outdoor unit: a grey casing with a dark round fan grille on its front.
    join('acBody', [box('case', (0.9, 0.36, 0.7), (0, 0, 0.35), mat('acGrey', (0.8, 0.81, 0.8), 0.5)), box('feet', (0.8, 0.4, 0.06), (0, 0, 0.03), dark)])
    grille = cyl('grille', 0.25, 0.25, 0.02, (-0.12, -0.185, 0.36), dark, 12, (math.radians(90), 0, 0))
    join('acFan', [grille])

    # Pitched sheet roof for a unit footprint (x and z from -0.5 to 0.5), ridge along x, 1 m rise, 3 sheet ribs per
    # slope. The game scales it to the shed: x by length, y by rise, z by span.
    def sheet_bm(down):
        bm = bmesh.new(); ribs = 8
        for side in (-1, 1):
            for k in range(ribs):
                z0, z1 = side * (0.5 * k / ribs), side * (0.5 * (k + 1) / ribs)
                y0, y1 = 1 - abs(z0) * 2, 1 - abs(z1) * 2
                lift = 0.012 if k % 2 else 0.0
                bm.faces.new([bm.verts.new((x, -z, y + lift)) for x, z, y in ((-0.52, z0, y0), (0.52, z0, y0), (0.52, z1, y1), (-0.52, z1, y1))])
        bm.normal_update()
        for f in bm.faces:
            if (f.normal.z < 0) != down: f.normal_flip()
        return bm
    join('roofSheet', [obj_from_bm('sheet', sheet_bm(False), tint)])
    join('roofUnder', [obj_from_bm('under', sheet_bm(True), mat('under', (0.42, 0.44, 0.45), 0.8))])
    join('roofRidge', [box('ridge', (1.06, 0.08, 0.03), (0, 0, 1.0), steel)])

    export('town.glb')


if __name__ == '__main__':
    build()
    print('town.glb', os.path.getsize(os.path.join(os.path.dirname(__file__), '..', '..', 'public', 'models', 'town.glb')), 'bytes')
