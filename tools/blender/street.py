"""Street parts for the roads around campus, modelled in Blender (bpy 5.x as a Python module).

    python3 tools/blender/street.py          # writes public/models/street.glb

src/world/roads.js lays the road surfaces, kerbs and footpaths along the mapped roads and places these parts on
them: cast-iron manhole covers on the bigger roads, and the painted speed breakers that sit on Electronic City's
side streets near junctions (street-level photos, 2025-26). Frame after export: x across the road, +z along it,
y up, origin on the road surface. The speed breaker spans x from -0.5 to 0.5 and is scaled to the road's width.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import bpy, bmesh
from props import reset, mat, join, export, obj_from_bm


def lathe(name, prof, seg, material):
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), h)) for a in (2 * math.pi * i / seg for i in range(seg))] for r, h in prof]
    for lo, hi in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((lo[i], lo[(i + 1) % seg], hi[(i + 1) % seg], hi[i]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material)


def build():
    reset()
    iron = mat('iron', (0.2, 0.2, 0.21), 0.5, 0.6)
    frame = mat('frame', (0.42, 0.41, 0.4), 0.8)
    yellow = mat('yellow', (0.86, 0.68, 0.12), 0.7)
    black = mat('black', (0.12, 0.12, 0.12), 0.8)

    # Manhole: a 0.6 m cast-iron lid in a square concrete frame, both a centimetre or two proud of the road.
    join('manholeFrame', [lathe('frame', [(0.42, 0.0), (0.42, 0.015), (0.35, 0.02)], 4, frame)])
    bpy.data.objects['manholeFrame'].rotation_euler = (0, 0, math.pi / 4)
    lid = lathe('lid', [(0.34, 0.0), (0.34, 0.022), (0.3, 0.026), (0.12, 0.026), (0.11, 0.03), (0.0, 0.03)], 16, iron)
    join('manholeLid', [lid])

    # Speed breaker: a rounded hump 0.9 m long and 9 cm high, in alternating yellow and black bands across the road.
    prof = [(-0.45, 0.0), (-0.3, 0.05), (-0.12, 0.085), (0.12, 0.085), (0.3, 0.05), (0.45, 0.0)]
    bands = 8
    for colour, m in (('Yellow', yellow), ('Black', black)):
        bm = bmesh.new()
        for k in range(bands):
            if (k % 2 == 0) != (colour == 'Yellow'): continue
            x0, x1 = -0.5 + k / bands, -0.5 + (k + 1) / bands
            a = [bm.verts.new((x0, -z, y)) for z, y in prof]
            b = [bm.verts.new((x1, -z, y)) for z, y in prof]
            for i in range(len(prof) - 1):
                bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
        bm.normal_update()
        for f in bm.faces:
            if f.normal.z < 0: f.normal_flip()
        join('hump' + colour, [obj_from_bm('hump' + colour, bm, m)])

    export('street.glb')


if __name__ == '__main__':
    build()
    print('street.glb', os.path.getsize(os.path.join(os.path.dirname(__file__), '..', '..', 'public', 'models', 'street.glb')), 'bytes')
