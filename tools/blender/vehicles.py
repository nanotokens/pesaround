"""Cars modelled in Blender (bpy 5.x as a Python module) and exported as glTF binaries.

    python3 tools/blender/vehicles.py         # writes public/models/{hatch,sedan,suv}.glb

The body is lofted from cross-sections: a side profile (roof, bonnet, boot), a plan (rounded nose and tail) and
a section (sill, flank, tumblehome, glasshouse, crowned roof). Wheel arches are cut into the section at the
wheels so the tyres show, and glass, trim and lights are picked per face. Dimensions match MODELS in
src/vehicles.js (length, width, height, wheelbase, wheel radius and track), so the physics hull is unchanged.

Mesh names are read by src/vehicles.js: names starting 'wheelF' and 'wheelR' spin (and the front ones steer),
everything else is the body. The material called 'paint' is white so the game can tint it per car.
"""
import math, os, sys, bpy, bmesh

sys.path.insert(0, os.path.dirname(__file__))
from props import OUT, reset, mat, obj_from_bm, box, cyl, tube, export  # noqa: E402


def B(x, y, z):
    """Game coords (x, y up, z forward) to Blender (x, -y forward, z up)."""
    return (x, -z, y)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def interp(keys, z, idx):
    if z <= keys[0][0]:
        return keys[0][idx]
    for a, b in zip(keys, keys[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return a[idx] + (b[idx] - a[idx]) * (smooth(t) if idx == 1 else t)
    return keys[-1][idx]


MATS = {}


def mats():
    MATS.update(
        paint=mat('paint', (1, 1, 1), 0.35),
        glass=mat('glass', (0.13, 0.17, 0.21), 0.1),
        trim=mat('trim', (0.09, 0.09, 0.1), 0.6),
        clad=mat('clad', (0.17, 0.17, 0.18), 0.8),
        lamp=mat('lamp', (0.95, 0.94, 0.88), 0.2),
        amber=mat('amber', (0.93, 0.55, 0.12), 0.3),
        tail=mat('tail', (0.62, 0.07, 0.07), 0.3),
        chrome=mat('chrome', (0.78, 0.8, 0.82), 0.2, 1.0),
        plate=mat('plate', (0.95, 0.95, 0.93), 0.5),
        tyre=mat('tyre', (0.07, 0.07, 0.075), 0.9),
        rim=mat('rim', (0.66, 0.68, 0.7), 0.3, 0.8),
    )


def body(spec):
    """Loft the shell. Returns the object and a function giving the half-width of the flank at z."""
    L, W, wb, r = spec['L'], spec['W'], spec['wb'], spec['r']
    keys, beltR, beltF, yb0 = spec['profile'], spec['belt'][0], spec['belt'][1], spec['yb']
    hl, hw = L / 2, W / 2
    R = r + 0.075
    wheels = [wb / 2, -wb / 2]
    zs = {round(-hl + L * i / 26, 4) for i in range(27)}
    for zw in wheels:
        for k in range(-6, 7):
            zs.add(round(zw + R * 1.02 * k / 6, 4))
    for k in keys:
        zs.add(round(k[0], 4))
    zs = sorted(z for z in zs if -hl <= z <= hl)

    def half(z):
        u = abs(z) / hl
        return max(hw * (1 - u ** 7) ** (1 / 7), hw * 0.62)

    def section(z):
        u = abs(z) / hl
        w = half(z)
        top = interp(keys, z, 1)
        g = interp(keys, z, 2)
        belt = min(beltR + (beltF - beltR) * (z + hl) / L, top - 0.12)
        yb = yb0 + 0.09 * u ** 6
        arch = yb
        for zw in wheels:
            d = z - zw
            if abs(d) < R:
                arch = max(arch, r + math.sqrt(R * R - d * d))
        lo = max(yb, arch)
        mid = max(yb + (belt - yb) * 0.42, lo + 0.06)
        wr = (w - 0.07) + ((w * 0.8) - (w - 0.07)) * g
        right = [
            (w - 0.16 if lo > yb + 0.01 else w - 0.1, yb if lo <= yb + 0.01 else lo - 0.01),
            (w - 0.012, lo + 0.035),
            (w, mid),
            (w - 0.03, belt),
            (w - 0.06 - 0.02 * g, belt + 0.035),
            (wr + 0.015, top - 0.06),
            (wr * 0.9, top - 0.008),
        ]
        ring = [(0.0, yb)] + right + [(0.0, top + 0.02)] + [(-x, y) for x, y in reversed(right)]
        return ring, g, top

    bm = bmesh.new()
    rings, info = [], []
    for z in zs:
        ring, g, top = section(z)
        rings.append([bm.verts.new(B(x, y, z)) for x, y in ring])
        info.append((z, g, top))
    n = len(rings[0])  # 16: 0 bottom centre, 1..7 right, 8 roof centre, 9..15 left
    strip_of = lambda j: j if j < 8 else 15 - j  # mirror strip index
    cabin_mid = spec['bpillar']
    MI = list(MATS)
    for i in range(len(rings) - 1):
        z0, g0, t0 = info[i]; z1, g1, t1 = info[i + 1]
        gz, zc = (g0 + g1) / 2, (z0 + z1) / 2
        for j in range(n):
            k = (j + 1) % n
            f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][k], rings[i][k]))
            s = strip_of(j)
            m = 'paint'
            if s in (0, 1):
                m = 'clad' if (s == 0 or spec.get('clad')) else 'trim'
            elif 0.02 < gz < 0.98 and s in (6, 7):
                m = 'glass'
            elif 0.02 < gz < 0.98 and s == 5:
                m = 'trim'
            elif gz >= 0.98 and s == 5:
                m = 'trim' if abs(zc - cabin_mid) < 0.06 or spec.get('cpillar', (9, 9))[0] < zc < spec.get('cpillar', (9, 9))[1] else 'glass'
            f.material_index = MI.index(m)
            f.smooth = True
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(ring)) if flip else ring)
        f.material_index = MI.index('paint')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces
            if a.normal.angle(b.normal, 0) > 0.75 or a.material_index != b.material_index and 'glass' in (MI[a.material_index], MI[b.material_index]):
                e.smooth = False
    me = bpy.data.meshes.new('body'); bm.to_mesh(me); bm.free()
    for m in MATS.values():
        me.materials.append(m)
    ob = bpy.data.objects.new('body', me); bpy.context.collection.objects.link(ob)
    return ob, half, section


def flat(name, w, h, z, y, x, material, d=0.02, face=1):
    """A thin panel on the nose (face=1) or tail (face=-1)."""
    return box(name, (w, d, h), B(x, y, z), material)


def wheel(name, x, z, r, width):
    side = 1 if x > 0 else -1
    parts = []
    t = cyl(name + '_tyre', r, r, width, B(x, r, z), MATS['tyre'], seg=18, rot=(0, math.pi / 2, 0))
    m = t.modifiers.new('bevel', 'BEVEL'); m.width = 0.05; m.segments = 2
    parts.append(t)
    rr = r * 0.64
    parts.append(cyl(name + '_rim', rr, rr, width + 0.012, B(x, r, z), MATS['rim'], seg=16, rot=(0, math.pi / 2, 0)))
    # five spokes and a hub cap on the outer face
    xo = x + side * (width / 2 + 0.008)
    for k in range(5):
        a = k * 2 * math.pi / 5
        parts.append(box(name + f'_sp{k}', (0.016, rr * 0.95, 0.05), B(xo, r + math.sin(a) * rr * 0.46, z - math.cos(a) * rr * 0.46),
                         MATS['chrome'], rot=(a, 0, 0)))
    parts.append(cyl(name + '_hub', 0.05, 0.04, 0.03, B(xo + side * 0.01, r, z), MATS['chrome'], seg=12, rot=(0, math.pi / 2, 0)))
    from props import join
    return join(name, parts)


def car(name, spec):
    reset(); mats()
    L, W, H, wb, r, track = spec['L'], spec['W'], spec['H'], spec['wb'], spec['r'], spec['track']
    hl = L / 2
    shell, half, section = body(spec)
    extra = []
    beltF, beltR = spec['belt'][1], spec['belt'][0]
    # headlamps, grille, bumper lip, fog lamps, number plates
    zf, zr = hl - 0.02, -hl + 0.02
    hy = spec['lampY']
    for s in (-1, 1):
        x = s * (W / 2 - 0.26)
        lz = hl - 0.07 - (0.02 if spec.get('swept') else 0)
        extra.append(box(f'hl{s}', (0.36, 0.06, 0.11), B(x, hy, lz), MATS['lamp'], rot=(0.25, 0, s * 0.18)))
        extra.append(box(f'ind{s}', (0.07, 0.05, 0.05), B(s * (W / 2 - 0.07), hy, lz - 0.06), MATS['amber'], rot=(0, 0, s * 0.6)))
        extra.append(box(f'tl{s}', (0.34, 0.05, 0.14), B(s * (W / 2 - 0.2), spec['tailY'], -hl + 0.06), MATS['tail'], rot=(-0.15, 0, -s * 0.25)))
        extra.append(box(f'mirror{s}', (0.16, 0.06, 0.1), B(s * (half(spec['mirror']) + 0.07), beltF + 0.08, spec['mirror']), MATS['paint'], bev=0.015))
        extra.append(box(f'mirrorg{s}', (0.13, 0.012, 0.07), B(s * (half(spec['mirror']) + 0.07), beltF + 0.08, spec['mirror'] - 0.03), MATS['trim']))
        # door handles and seams
        for zz in spec['doors']:
            extra.append(box(f'h{s}{zz}', (0.02, 0.14, 0.03), B(s * (half(zz) + 0.004), beltF - 0.1, zz - 0.2), MATS['trim']))
        for zz in spec['seams']:
            extra.append(box(f'seam{s}{zz}', (0.008, 0.008, beltF - spec['yb'] - 0.25), B(s * (half(zz) + 0.002), (beltF + spec['yb']) / 2 + 0.08, zz), MATS['trim']))
        if spec.get('rails'):
            extra.append(box(f'rail{s}', (0.04, spec['rails'], 0.04), B(s * (W / 2 * 0.72), H + 0.04, spec['roofZ']), MATS['trim'], bev=0.01))
    extra.append(box('grille', (W * 0.46, 0.04, spec['grilleH']), B(0, spec['grilleY'], hl - 0.02), MATS['trim']))
    extra.append(box('grillebar', (W * 0.44, 0.045, 0.025), B(0, spec['grilleY'] + spec['grilleH'] * 0.2, hl - 0.015), MATS['chrome']))
    extra.append(box('lip', (W * 0.82, 0.08, 0.1), B(0, spec['yb'] + 0.12, hl - 0.03), MATS['clad']))
    extra.append(box('dam', (W * 0.86, 0.08, 0.12), B(0, spec['yb'] + 0.14, -hl + 0.04), MATS['clad']))
    extra.append(box('plateF', (0.5, 0.012, 0.12), B(0, spec['yb'] + 0.27, hl + 0.005), MATS['plate']))
    extra.append(box('plateR', (0.5, 0.012, 0.12), B(0, spec['tailY'] - 0.2, -hl - 0.005), MATS['plate']))
    extra.append(box('wiper', (0.55, 0.01, 0.015), B(-0.2, beltF + 0.04, spec['wiperZ']), MATS['trim']))
    from props import join
    join('body', [shell] + extra)
    tw = track / 2
    for zt, tag in ((wb / 2, 'wheelF'), (-wb / 2, 'wheelR')):
        for s in (-1, 1):
            wheel(f'{tag}{"L" if s < 0 else "R"}', s * tw, zt, r, 0.19)
    export(f'{name}.glb')


SPECS = {
    # Maruti Swift / Hyundai i20 sized hatch
    'hatch': dict(L=3.85, W=1.7, H=1.5, wb=2.45, r=0.3, track=1.46, yb=0.17, belt=(0.98, 0.93),
                  profile=[(-1.925, 1.0, 0), (-1.86, 1.42, 1), (-1.7, 1.49, 1), (0.42, 1.5, 1), (1.12, 1.0, 0), (1.925, 0.8, 0)],
                  bpillar=-0.42, cpillar=(-1.4, -1.25), mirror=0.95, doors=(0.6, -0.5), seams=(0.92, -0.18, -1.08),
                  lampY=0.84, tailY=0.98, grilleY=0.58, grilleH=0.16, wiperZ=1.05),
    # Honda City / Hyundai Verna sized saloon
    'sedan': dict(L=4.5, W=1.74, H=1.47, wb=2.6, r=0.31, track=1.5, yb=0.16, belt=(1.0, 0.9),
                  profile=[(-2.25, 0.96, 0), (-1.86, 1.02, 0), (-1.3, 1.42, 1), (-0.95, 1.47, 1), (0.42, 1.47, 1), (1.15, 0.98, 0), (2.25, 0.78, 0)],
                  bpillar=-0.32, mirror=1.0, doors=(0.62, -0.42), seams=(0.98, -0.12, -1.06),
                  lampY=0.82, tailY=0.95, grilleY=0.56, grilleH=0.14, wiperZ=1.1, swept=True),
    # Creta / Brezza sized compact SUV
    'suv': dict(L=4.3, W=1.79, H=1.68, wb=2.6, r=0.36, track=1.54, yb=0.24, belt=(1.16, 1.1), clad=True,
                profile=[(-2.15, 1.22, 0), (-2.07, 1.6, 1), (-1.85, 1.67, 1), (0.48, 1.68, 1), (1.05, 1.17, 0), (2.15, 1.04, 0)],
                bpillar=-0.36, cpillar=(-1.55, -1.38), mirror=0.98, doors=(0.62, -0.46), seams=(0.96, -0.14, -1.12),
                lampY=1.0, tailY=1.16, grilleY=0.74, grilleH=0.24, wiperZ=1.02, rails=2.0, roofZ=-0.6),
}

if __name__ == '__main__':
    for k, v in SPECS.items():
        car(k, v)
    for k in SPECS:
        print(k, os.path.getsize(os.path.join(OUT, k + '.glb')), 'bytes')
