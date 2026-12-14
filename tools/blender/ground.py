"""Ground cover for the land around campus, modelled in Blender (bpy 5.x as a Python module).

    python3 tools/blender/ground.py          # writes public/models/ground.glb

src/world/cover.js scatters these parts over the terrain by land cover (dry grass on open ground, lusher grass
on lawns and fields, lantana scrub, laterite rocks, reeds at the lake edge), skipping roads, paving and
buildings. References: Electronic City and campus photos (2025-26): straw-coloured Deccan grass in the dry
months, low lantana thickets on empty plots, red laterite boulders, cattail reeds around Komapana lake.
Frame after export: y up, origin on the ground, parts roughly centred on the origin.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(__file__))
import bpy, bmesh
from props import reset, mat, export, obj_from_bm


def blades(name, n, h, spread, lean, width, material, seed):
    """A tuft of n tapered, curved blades rising from a small patch. Blender coords: z up."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    for _ in range(n):
        a = rnd.uniform(0, 2 * math.pi); r = rnd.uniform(0, spread)
        x0, y0 = r * math.cos(a), r * math.sin(a)
        hh = h * rnd.uniform(0.6, 1.15); w = width * rnd.uniform(0.7, 1.2)
        d = rnd.uniform(0, 2 * math.pi); bend = lean * rnd.uniform(0.3, 1.0) * hh
        nx, ny = -math.sin(d), math.cos(d)           # blade width runs across its bending direction
        ring = []
        for t in (0.0, 0.55):
            off = bend * t * t
            cx, cy, cz = x0 + math.cos(d) * off, y0 + math.sin(d) * off, hh * t
            ww = w * (1 - t * 0.7) / 2
            ring.append((bm.verts.new((cx - nx * ww, cy - ny * ww, cz)), bm.verts.new((cx + nx * ww, cy + ny * ww, cz))))
        tip = bm.verts.new((x0 + math.cos(d) * bend, y0 + math.sin(d) * bend, hh))
        for (a0, a1), (b0, b1) in zip(ring, ring[1:]):
            bm.faces.new((a0, a1, b1, b0))
        bm.faces.new((ring[-1][0], ring[-1][1], tip))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material)


def lump(name, r, squash, jitter, subdiv, material, seed, loc=(0, 0, 0)):
    """A jittered icosphere: a rock or one blob of a bush."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    seen = {}
    for v in bm.verts:
        k = tuple(round(c, 4) for c in v.co)
        s = seen.setdefault(k, 1 + rnd.uniform(-jitter, jitter))
        v.co.x = v.co.x * s + loc[0]; v.co.y = v.co.y * s + loc[1]; v.co.z = v.co.z * s * squash + loc[2]
    return obj_from_bm(name, bm, material)


def group(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def build():
    reset()
    straw = mat('straw', (0.72, 0.62, 0.38), 0.9)
    straw2 = mat('strawDark', (0.55, 0.5, 0.3), 0.9)
    green = mat('grass', (0.5, 0.66, 0.24), 0.85)
    green2 = mat('grassDark', (0.4, 0.55, 0.2), 0.85)
    leaf = mat('leaf', (0.25, 0.36, 0.15), 0.8)
    leaf2 = mat('leafLight', (0.36, 0.47, 0.2), 0.8)
    bloom = mat('bloom', (0.92, 0.55, 0.25), 0.7)
    rock = mat('laterite', (0.55, 0.36, 0.26), 0.95)
    rock2 = mat('granite', (0.52, 0.5, 0.47), 0.9)
    reed = mat('reed', (0.45, 0.5, 0.26), 0.85)
    head = mat('cattail', (0.36, 0.24, 0.14), 0.9)

    # Dry Deccan grass: thin straw blades, mostly upright, with a few darker old stems.
    group('grassDry', [blades('a', 16, 0.5, 0.14, 0.35, 0.035, straw, 1), blades('b', 7, 0.38, 0.1, 0.5, 0.03, straw2, 2)])
    # Lawn and field grass: shorter, denser and green.
    group('grassGreen', [blades('a', 18, 0.28, 0.16, 0.3, 0.04, green, 3), blades('b', 8, 0.22, 0.12, 0.4, 0.04, green2, 4)])

    # Lantana scrub: a low mound of leafy blobs about 1.2 m across with small orange flower heads.
    rnd = random.Random(7); parts = []
    for i in range(6):
        a = i / 6 * 2 * math.pi + rnd.uniform(-0.3, 0.3); rr = rnd.uniform(0.2, 0.4)
        parts.append(lump('l%d' % i, rnd.uniform(0.3, 0.45), 0.75, 0.22, 1, leaf if i % 2 else leaf2, 10 + i,
                          (rr * math.cos(a), rr * math.sin(a), rnd.uniform(0.25, 0.45))))
    parts.append(lump('top', 0.4, 0.8, 0.2, 1, leaf2, 20, (0, 0, 0.6)))
    for i in range(9):
        a = rnd.uniform(0, 2 * math.pi); h = rnd.uniform(0.3, 0.85); rr = 0.55 - abs(h - 0.55) * 0.6
        parts.append(lump('f%d' % i, 0.05, 1, 0.1, 0, bloom, 30 + i, (rr * math.cos(a), rr * math.sin(a), h)))
    group('shrub', parts)

    # Rocks: a red laterite boulder and a grey granite one, both sitting a little into the ground.
    group('rockRed', [lump('r', 0.45, 0.55, 0.28, 1, rock, 40, (0, 0, 0.08))])
    group('rockGrey', [lump('r', 0.35, 0.7, 0.3, 1, rock2, 41, (0, 0, 0.1)), lump('s', 0.18, 0.6, 0.3, 1, rock2, 42, (0.38, 0.1, 0.02))])

    # Reeds at the water's edge: tall blades and a few cattail heads on stems.
    parts = [blades('a', 22, 1.3, 0.22, 0.18, 0.03, reed, 50)]
    rnd = random.Random(51)
    for i in range(4):
        x, y, h = rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), rnd.uniform(1.2, 1.55)
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=0.045, radius2=0.04, depth=0.22)
        bmesh.ops.translate(bm, vec=(x, y, h), verts=bm.verts)
        parts.append(obj_from_bm('c%d' % i, bm, head))
    group('reeds', parts)

    export('ground.glb')


if __name__ == '__main__':
    build()
