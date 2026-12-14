"""Two-wheelers modelled in Blender (bpy 5.x as a Python module) and exported as glTF binaries.

    python3 tools/blender/bikes.py            # writes public/models/{duke,guerrilla,scooter,cycle}.glb

Each bike is built from the parts a rider would recognise: tyres with tread shoulders, cast or spoked wheels with
disc brakes, a frame of bent tubes, the engine with its cylinder and sump, exhaust, tank, seat, tail, lamps,
mirrors, forks and bars. Dimensions match MODELS in src/vehicles.js (wheelbase wb, wheel radius r, length and
width), so the physics hull is unchanged.

Names are read by src/vehicles.js: objects whose names start 'wheelF' and 'wheelR' spin, 'steer' objects turn
about the front axle line with the bars, and everything else is the body. The material called 'paint' is white
so the game can tint it per bike. Frame here is the game's: x right, y up, z forward, origin on the ground
between the wheels.
"""
import math, os, sys, bpy, bmesh

sys.path.insert(0, os.path.dirname(__file__))
from props import OUT, reset, mat, obj_from_bm, box, cyl, tube, join, export  # noqa: E402


def B(x, y, z):
    """Game coords (x, y up, z forward) to Blender (x, -y forward, z up)."""
    return (x, -z, y)


M = {}


def mats():
    M.update(
        paint=mat('paint', (1, 1, 1), 0.3),
        black=mat('black', (0.07, 0.07, 0.08), 0.5),
        matte=mat('matte', (0.13, 0.13, 0.14), 0.85),
        engine=mat('engine', (0.24, 0.25, 0.27), 0.55, 0.4),
        alu=mat('alu', (0.62, 0.64, 0.67), 0.35, 0.8),
        chrome=mat('chrome', (0.82, 0.84, 0.86), 0.15, 1.0),
        gold=mat('gold', (0.78, 0.55, 0.16), 0.3, 0.8),
        orange=mat('orange', (0.93, 0.42, 0.1), 0.35),
        tyre=mat('tyre', (0.06, 0.06, 0.065), 0.95),
        seat=mat('seat', (0.1, 0.09, 0.09), 0.8),
        lamp=mat('lamp', (0.96, 0.95, 0.9), 0.15),
        amber=mat('amber', (0.95, 0.56, 0.12), 0.3),
        tail=mat('tail', (0.65, 0.06, 0.06), 0.3),
        plate=mat('plate', (0.95, 0.95, 0.92), 0.5),
        disc=mat('disc', (0.55, 0.56, 0.58), 0.4, 0.9),
        glass=mat('glass', (0.2, 0.24, 0.28), 0.1),
    )


def T(name, pts, r, m, seg=6):
    """A bent tube through game-frame points."""
    return tube(name, [B(*p) for p in pts], r, m, seg)


def Bx(name, size, at, m, rx=0.0, ry=0.0, bev=0.0):
    """A box sized (x, y, z) in the game frame, pitched by rx (nose down positive) and yawed by ry."""
    sx, sy, sz = size
    return box(name, (sx, sz, sy), B(*at), m, rot=(rx, 0, ry), bev=bev)


def Cx(name, r1, r2, h, at, m, axis='x', seg=12):
    """A cylinder along a game axis ('x' across the bike, 'y' up, 'z' along it)."""
    rot = {'x': (0, math.pi / 2, 0), 'y': (0, 0, 0), 'z': (math.pi / 2, 0, 0)}[axis]
    return cyl(name, r1, r2, h, B(*at), m, seg=seg, rot=rot)


def blob(name, at, scale, m, seg=14):
    """A smooth ellipsoid (tanks, side panels, cowls), scale given in the game frame."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=0.5)
    sx, sy, sz = scale
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=bm.verts)
    ob = obj_from_bm(name, bm, m); ob.location = B(*at)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def wheel(tag, z, r, width, style, rim_m='black'):
    """Tyre, rim, spokes, hub and disc at axle (0, r, z). style: 'cast' (Y spokes), 'wire', 'scooter', 'cycle'."""
    parts = []
    tyre_r = 0.065 if style != 'cycle' else 0.018
    if style == 'cycle':
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=False, segments=32, radius=r - tyre_r)
        ob = obj_from_bm(tag + '_tyre', bm, M['tyre'])
        ob.rotation_euler = (0, math.pi / 2, 0); ob.location = B(0, r, z)
        mod = ob.modifiers.new('skin', 'SCREW')
        bpy.data.objects.remove(ob)
        # a torus reads best for a thin bicycle tyre
        bm = bmesh.new()
        ring_r, tube_r, nu, nv = r - tyre_r, tyre_r, 32, 6
        verts = []
        for i in range(nu):
            a = 2 * math.pi * i / nu
            row = []
            for j in range(nv):
                b = 2 * math.pi * j / nv
                d = ring_r + tube_r * math.cos(b)
                row.append(bm.verts.new((tube_r * math.sin(b), d * math.cos(a), d * math.sin(a))))
            verts.append(row)
        for i in range(nu):
            for j in range(nv):
                bm.faces.new((verts[i][j], verts[(i + 1) % nu][j], verts[(i + 1) % nu][(j + 1) % nv], verts[i][(j + 1) % nv]))
        ob = obj_from_bm(tag + '_tyre', bm, M['tyre']); ob.location = B(0, r, z)
        for p in ob.data.polygons:
            p.use_smooth = True
        parts.append(ob)
        rim = r - tyre_r * 2.2
        parts.append(Cx(tag + '_rim', rim, rim, 0.022, (0, r, z), M['alu'], seg=32))
        parts.append(Cx(tag + '_rimin', rim - 0.02, rim - 0.02, 0.03, (0, r, z), M['tyre'], seg=32))
        for k in range(18):
            a = k * 2 * math.pi / 18
            side = 0.018 if k % 2 else -0.018
            parts.append(T(f'{tag}_sp{k}', [(side, r, z), (0, r + math.sin(a) * rim * 0.97, z + math.cos(a) * rim * 0.97)], 0.0022, M['chrome'], 2))
        parts.append(Cx(tag + '_hub', 0.025, 0.025, 0.1, (0, r, z), M['alu'], seg=10))
        return join(tag, parts)

    t = Cx(tag + '_tyre', r, r, width, (0, r, z), M['tyre'], seg=28)
    m = t.modifiers.new('bevel', 'BEVEL'); m.width = width * 0.38; m.segments = 3; m.limit_method = 'ANGLE'
    parts.append(t)
    rim = r - 0.07 if style != 'scooter' else r - 0.09
    parts.append(Cx(tag + '_rim', rim, rim, width * 0.72, (0, r, z), M[rim_m], seg=28))
    parts.append(Cx(tag + '_rimlip', rim - 0.012, rim - 0.012, width * 0.75, (0, r, z), M['alu'], seg=28))
    parts.append(Cx(tag + '_well', rim - 0.025, rim - 0.025, width * 0.78, (0, r, z), M['matte'], seg=24))
    if style == 'wire':
        for k in range(28):
            a = k * 2 * math.pi / 28
            side = 0.045 if k % 2 else -0.045
            parts.append(T(f'{tag}_sp{k}', [(side, r, z), (0, r + math.sin(a) * (rim - 0.03), z + math.cos(a) * (rim - 0.03))], 0.003, M['chrome'], 2))
    else:
        n = 5 if style == 'scooter' else 6
        for k in range(n):
            a = k * 2 * math.pi / n
            for s in (-1, 1):
                parts.append(Bx(f'{tag}_sp{k}{s}', (0.02, (rim - 0.05) * 0.95, 0.032),
                                (s * width * 0.18, r + math.sin(a) * (rim - 0.05) * 0.48, z + math.cos(a) * (rim - 0.05) * 0.48), M[rim_m], rx=-a + math.pi / 2))
    parts.append(Cx(tag + '_hub', 0.055, 0.055, width * 0.9, (0, r, z), M['alu'], seg=14))
    parts.append(Cx(tag + '_axle', 0.014, 0.014, width + 0.1, (0, r, z), M['chrome'], seg=8))
    if style != 'scooter' or tag == 'wheelF':
        d = min(rim - 0.04, 0.16 if tag == 'wheelF' else 0.12)
        parts.append(Cx(tag + '_disc', d, d, 0.006, (-width * 0.5 - 0.012, r, z), M['disc'], seg=24))
        parts.append(Cx(tag + '_carrier', d * 0.55, d * 0.55, 0.008, (-width * 0.5 - 0.012, r, z), M['alu'], seg=12))
    return join(tag, parts)


def mirrors(y, z, half, m='black'):
    p = []
    for s in (-1, 1):
        p.append(T(f'steer_mirstem{s}', [(s * (half - 0.06), y, z), (s * (half + 0.0), y + 0.08, z - 0.03), (s * (half + 0.03), y + 0.13, z - 0.05)], 0.007, M['black'], 3))
        p.append(blob(f'steer_mir{s}', (s * (half + 0.05), y + 0.155, z - 0.055), (0.12, 0.065, 0.03), M[m], 10))
    return p


def bars(y, z, half, rise=0.04):
    p = [T('steer_bar', [(-half, y + rise, z - 0.05), (-half * 0.6, y + rise * 0.6, z - 0.02), (0, y, z), (half * 0.6, y + rise * 0.6, z - 0.02), (half, y + rise, z - 0.05)], 0.011, M['black'], 4)]
    for s in (-1, 1):
        p.append(Cx(f'steer_grip{s}', 0.017, 0.017, 0.12, (s * (half - 0.03), y + rise, z - 0.05), M['matte'], 'x', 10))
        p.append(Bx(f'steer_lever{s}', (0.16, 0.012, 0.025), (s * (half - 0.12), y + rise - 0.005, z + 0.04), M['alu'], ry=s * 0.25))
        p.append(Bx(f'steer_switch{s}', (0.05, 0.04, 0.045), (s * (half - 0.17), y + rise, z - 0.04), M['black']))
    p.append(Cx('steer_clamp', 0.03, 0.03, 0.08, (0, y - 0.01, z), M['alu'], 'x', 10))
    return p


def forks(wb, r, top_y, rake, sep, m_upper, m_lower, usd=False):
    """Two fork legs from the axle up and back to the yokes; returns parts and the top point."""
    zf = wb / 2
    p = []
    L = (top_y - r) / math.cos(rake)
    top_z = zf - math.sin(rake) * L
    for s in (-1, 1):
        x = s * sep
        mid = (x, r + (top_y - r) * 0.45, zf - math.sin(rake) * L * 0.45)
        lo, up = (m_upper, m_lower) if usd else (m_lower, m_upper)
        p.append(T(f'steer_leglo{s}', [(x, r, zf), mid], 0.03 if usd else 0.026, M[lo], 8))
        p.append(T(f'steer_legup{s}', [mid, (x, top_y, top_z)], 0.026 if usd else 0.022, M[up], 8))
    p.append(Bx('steer_yokeLo', (sep * 2 + 0.08, 0.035, 0.08), (0, top_y - 0.13, top_z + 0.02), M['alu'], rx=rake))
    p.append(Bx('steer_yokeHi', (sep * 2 + 0.08, 0.03, 0.08), (0, top_y, top_z), M['alu'], rx=rake))
    p.append(Cx('steer_caliper', 0.035, 0.035, 0.06, (-sep - 0.01, r + 0.08, zf - 0.08), M['gold' if usd else 'black'], 'x', 8))
    return p, (top_y, top_z)


def plate_and_lamps(y, z, tail_m='tail'):
    p = [Bx('plateR', (0.2, 0.12, 0.01), (0, y - 0.12, z - 0.04), M['plate'], rx=-0.25),
         Bx('tailLamp', (0.12, 0.04, 0.03), (0, y + 0.02, z), M[tail_m])]
    for s in (-1, 1):
        p.append(T(f'indR{s}', [(s * 0.04, y - 0.04, z - 0.02), (s * 0.13, y - 0.04, z - 0.04)], 0.006, M['black'], 3))
        p.append(Cx(f'indRl{s}', 0.018, 0.018, 0.04, (s * 0.15, y - 0.04, z - 0.045), M['amber'], 'x', 8))
    p.append(T('hugger', [(0, y - 0.1, z - 0.04), (0, y - 0.25, z - 0.15)], 0.008, M['black'], 3))
    return p


def finish(name):
    body = [o for o in bpy.data.objects if not (o.name.startswith('wheel') or o.name.startswith('steer'))]
    steer = [o for o in bpy.data.objects if o.name.startswith('steer')]
    if body:
        join('body', body)
    if steer:
        join('steer', steer)
    export(f'{name}.glb')


# ---------------------------------------------------------------------------------------------------------------
def duke():
    """KTM 250 Duke: orange trellis frame, angular tank with shrouds, split seat, underbelly exhaust, USD forks."""
    reset(); mats()
    wb, r = 1.36, 0.3
    wheel('wheelF', wb / 2, r, 0.11, 'cast', 'orange')
    wheel('wheelR', -wb / 2, r, 0.15, 'cast', 'orange')
    f, (ty, tz) = forks(wb, r, 0.96, 0.43, 0.09, 'gold', 'black', usd=True)
    f += bars(ty + 0.06, tz - 0.06, 0.37, 0.03)
    f += mirrors(ty + 0.09, tz - 0.06, 0.3)
    # angular headlamp mask and small fly screen
    f.append(Bx('steer_mask', (0.2, 0.22, 0.12), (0, ty - 0.12, tz + 0.12), M['black'], rx=0.35, bev=0.02))
    f.append(Bx('steer_lens', (0.13, 0.1, 0.02), (0, ty - 0.13, tz + 0.185), M['lamp'], rx=0.35))
    f.append(Bx('steer_drl', (0.16, 0.015, 0.02), (0, ty - 0.06, tz + 0.17), M['lamp'], rx=0.35))
    f.append(Bx('steer_screen', (0.16, 0.12, 0.01), (0, ty, tz + 0.12), M['glass'], rx=0.6))
    f.append(Bx('steer_guard', (0.13, 0.03, 0.38), (0, r + 0.33, wb / 2 + 0.02), M['paint'], rx=-0.15, bev=0.01))
    for s in (-1, 1):
        f.append(Bx(f'steer_indF{s}', (0.05, 0.025, 0.025), (s * 0.13, ty - 0.17, tz + 0.1), M['amber']))
    # trellis frame: two side rails from steering head to swingarm pivot, with diagonals
    head = (0, 0.86, 0.5)
    for s in (-1, 1):
        x = s * 0.13
        T(f'frame{s}a', [(s * 0.04, 0.88, 0.46), (x, 0.82, 0.22), (x, 0.7, -0.02), (x, 0.47, -0.12)], 0.013, M['orange'])
        T(f'frame{s}b', [(s * 0.04, 0.78, 0.48), (x, 0.6, 0.3), (x, 0.47, 0.12)], 0.013, M['orange'])
        T(f'frame{s}c', [(x, 0.82, 0.22), (x, 0.6, 0.3)], 0.01, M['orange'])
        T(f'frame{s}d', [(x, 0.7, -0.02), (x, 0.6, 0.3)], 0.01, M['orange'])
        T(f'subframe{s}', [(x, 0.7, -0.02), (s * 0.09, 0.8, -0.45), (s * 0.07, 0.86, -0.62)], 0.011, M['orange'])
        T(f'swing{s}', [(s * 0.12, 0.45, -0.12), (s * 0.1, 0.38, -0.4), (s * 0.08, r, -wb / 2)], 0.022, M['black'])
        T(f'peg{s}', [(s * 0.12, 0.36, -0.12), (s * 0.24, 0.36, -0.12)], 0.012, M['alu'])
        T(f'rpeg{s}', [(s * 0.1, 0.52, -0.4), (s * 0.2, 0.52, -0.42)], 0.01, M['alu'])
    Cx('head', 0.035, 0.035, 0.18, head, M['orange'], 'y', 10)
    # engine: crankcase, inclined cylinder, sump, radiator
    Bx('crank', (0.3, 0.24, 0.36), (0, 0.4, 0.02), M['engine'], bev=0.03)
    Bx('cylinder', (0.2, 0.24, 0.2), (0, 0.6, 0.2), M['engine'], rx=-0.35, bev=0.02)
    for k in range(4):
        Bx(f'fin{k}', (0.22, 0.012, 0.22), (0, 0.55 + k * 0.035, 0.21 - k * 0.012), M['alu'], rx=-0.35)
    Cx('cover', 0.1, 0.1, 0.04, (0.16, 0.4, 0.02), M['alu'], 'x', 16)
    Bx('radiator', (0.26, 0.24, 0.04), (0, 0.62, 0.38), M['black'], rx=-0.2)
    # tank, shrouds, seats, tail
    Bx('tank', (0.3, 0.2, 0.44), (0, 0.9, 0.18), M['paint'], rx=0.12, bev=0.06)
    Bx('tankTop', (0.22, 0.06, 0.3), (0, 1.0, 0.14), M['paint'], rx=0.2, bev=0.03)
    for s in (-1, 1):
        Bx(f'shroud{s}', (0.04, 0.2, 0.34), (s * 0.17, 0.82, 0.33), M['paint'], rx=0.3, ry=s * 0.12, bev=0.015)
        Bx(f'shroudBlk{s}', (0.03, 0.12, 0.2), (s * 0.18, 0.74, 0.4), M['black'], rx=0.3)
        Bx(f'sidePanel{s}', (0.03, 0.1, 0.32), (s * 0.12, 0.78, -0.42), M['black'], rx=-0.25)
    Bx('seat', (0.26, 0.07, 0.42), (0, 0.85, -0.2), M['seat'], rx=-0.12, bev=0.03)
    Bx('pillion', (0.2, 0.06, 0.26), (0, 0.93, -0.5), M['seat'], rx=-0.2, bev=0.02)
    Bx('tailPiece', (0.16, 0.06, 0.24), (0, 0.92, -0.72), M['paint'], rx=-0.3, bev=0.02)
    plate_and_lamps(0.9, -0.84)
    # underbelly exhaust with header
    T('header', [(0.05, 0.62, 0.3), (0.06, 0.4, 0.36), (0.04, 0.2, 0.2), (0.0, 0.17, 0.0)], 0.022, M['chrome'])
    Bx('muffler', (0.18, 0.12, 0.3), (0, 0.17, -0.1), M['black'], bev=0.03)
    Cx('tip', 0.03, 0.03, 0.06, (0.08, 0.18, -0.27), M['alu'], 'z', 10)
    Cx('shock', 0.028, 0.028, 0.3, (0.04, 0.55, -0.22), M['orange'], 'y', 8)
    T('chain', [(0.1, 0.42, 0.04), (0.1, 0.36, -0.3), (0.1, r + 0.07, -wb / 2)], 0.008, M['matte'], 3)
    finish('duke')


def guerrilla():
    """Royal Enfield Guerrilla 450: round lamp, teardrop tank, flat single seat, upswept side exhaust, wire wheels."""
    reset(); mats()
    wb, r = 1.44, 0.31
    wheel('wheelF', wb / 2, r, 0.11, 'cast')
    wheel('wheelR', -wb / 2, r, 0.15, 'cast')
    f, (ty, tz) = forks(wb, r, 0.96, 0.44, 0.1, 'chrome', 'black')
    f += bars(ty + 0.08, tz - 0.06, 0.39, 0.05)
    f += mirrors(ty + 0.12, tz - 0.06, 0.32)
    f.append(Cx('steer_lampBody', 0.1, 0.09, 0.12, (0, ty - 0.1, tz + 0.13), M['black'], 'z', 18))
    f.append(Cx('steer_lampLens', 0.085, 0.085, 0.01, (0, ty - 0.1, tz + 0.195), M['lamp'], 'z', 18))
    f.append(Cx('steer_lampRing', 0.1, 0.1, 0.012, (0, ty - 0.1, tz + 0.19), M['chrome'], 'z', 18))
    for s in (-1, 1):
        f.append(Cx(f'steer_indF{s}', 0.02, 0.02, 0.05, (s * 0.14, ty - 0.14, tz + 0.1), M['amber'], 'z', 8))
    f.append(Cx('steer_clocks', 0.055, 0.055, 0.03, (0, ty + 0.09, tz - 0.04), M['black'], 'y', 14))
    f.append(Bx('steer_guard', (0.14, 0.03, 0.42), (0, r + 0.34, wb / 2 + 0.03), M['paint'], rx=-0.15, bev=0.01))
    # double-cradle frame
    for s in (-1, 1):
        x = s * 0.1
        T(f'spine{s}', [(s * 0.03, 0.88, 0.48), (x, 0.84, 0.15), (x, 0.8, -0.1), (s * 0.12, 0.72, -0.55), (s * 0.1, 0.76, -0.72)], 0.014, M['black'])
        T(f'down{s}', [(s * 0.03, 0.78, 0.5), (x, 0.5, 0.38), (x, 0.2, 0.22), (x, 0.18, -0.08), (x, 0.42, -0.14)], 0.014, M['black'])
        T(f'swing{s}', [(s * 0.12, 0.42, -0.14), (s * 0.11, r + 0.02, -wb / 2)], 0.02, M['black'])
        T(f'shock{s}', [(s * 0.12, r + 0.05, -wb / 2 + 0.12), (s * 0.12, 0.74, -0.5)], 0.02, M['chrome'], 6)
        T(f'peg{s}', [(s * 0.11, 0.33, -0.1), (s * 0.24, 0.33, -0.1)], 0.012, M['alu'])
        T(f'grab{s}', [(s * 0.13, 0.8, -0.45), (s * 0.13, 0.84, -0.7)], 0.01, M['black'])
    Cx('head', 0.035, 0.035, 0.2, (0, 0.85, 0.5), M['black'], 'y', 10)
    # engine: big single with an upright finned barrel
    Bx('crank', (0.32, 0.26, 0.38), (0, 0.38, 0.03), M['engine'], bev=0.04)
    Bx('barrel', (0.2, 0.26, 0.2), (0, 0.62, 0.12), M['engine'], rx=-0.12, bev=0.02)
    for k in range(5):
        Bx(f'fin{k}', (0.24, 0.012, 0.24), (0, 0.54 + k * 0.035, 0.125), M['alu'], rx=-0.12)
    Cx('cover', 0.11, 0.11, 0.04, (0.17, 0.38, 0.03), M['alu'], 'x', 18)
    Cx('coverL', 0.08, 0.08, 0.04, (-0.17, 0.4, -0.05), M['alu'], 'x', 18)
    # teardrop tank with knee recesses, seat, side panels
    blob('tank', (0, 0.9, 0.2), (0.3, 0.22, 0.56), M['paint'], 18)
    for s in (-1, 1):
        Bx(f'knee{s}', (0.02, 0.07, 0.12), (s * 0.13, 0.86, 0.04), M['matte'])
        blob(f'panel{s}', (s * 0.12, 0.66, -0.28), (0.06, 0.16, 0.24), M['paint'], 12)
    Cx('cap', 0.035, 0.035, 0.015, (0, 1.01, 0.26), M['chrome'], 'y', 12)
    Bx('seat', (0.3, 0.08, 0.62), (0, 0.82, -0.3), M['seat'], rx=-0.05, bev=0.035)
    Bx('rearGuard', (0.16, 0.03, 0.4), (0, 0.72, -0.82), M['paint'], rx=-0.55, bev=0.01)
    plate_and_lamps(0.72, -0.9)
    # upswept exhaust on the right
    T('header', [(0.04, 0.6, 0.24), (0.1, 0.36, 0.34), (0.16, 0.24, 0.1), (0.2, 0.32, -0.3)], 0.024, M['chrome'])
    Cx('muffler', 0.055, 0.045, 0.46, (0.21, 0.44, -0.55), M['black'], 'z', 14).rotation_euler.x += 0.35
    T('chain', [(-0.11, 0.4, 0.05), (-0.11, 0.34, -0.3), (-0.11, r + 0.07, -wb / 2)], 0.008, M['matte'], 3)
    finish('guerrilla')


def scooter():
    """Activa/Jupiter-style scooter: step-through body, leg shield, floorboard, under-seat engine, 10-12 in wheels."""
    reset(); mats()
    wb, r = 1.26, 0.24
    wheel('wheelF', wb / 2, r, 0.1, 'scooter', 'black')
    wheel('wheelR', -wb / 2, r, 0.11, 'scooter', 'black')
    f, (ty, tz) = forks(wb, r, 0.84, 0.48, 0.06, 'black', 'black')
    f.append(blob('steer_apron', (0, 0.66, 0.5), (0.44, 0.7, 0.14), M['paint'], 18))
    f.append(Bx('steer_apronIn', (0.36, 0.5, 0.04), (0, 0.62, 0.42), M['matte'], rx=0.25, bev=0.02))
    f.append(Bx('steer_cowl', (0.56, 0.12, 0.2), (0, 1.0, 0.42), M['paint'], rx=0.1, bev=0.05))
    f.append(Bx('steer_lamp', (0.2, 0.06, 0.04), (0, 1.0, 0.53), M['lamp'], rx=0.1, bev=0.01))
    f.append(Bx('steer_dash', (0.2, 0.03, 0.1), (0, 1.07, 0.36), M['glass'], rx=-0.3))
    for s in (-1, 1):
        f.append(Bx(f'steer_indF{s}', (0.06, 0.03, 0.03), (s * 0.22, 1.0, 0.5), M['amber']))
        f.append(Cx(f'steer_grip{s}', 0.018, 0.018, 0.12, (s * 0.31, 1.0, 0.38), M['matte'], 'x', 10))
        f.append(Bx(f'steer_lever{s}', (0.14, 0.012, 0.025), (s * 0.24, 1.0, 0.45), M['alu'], ry=s * 0.25))
    f += mirrors(1.02, 0.4, 0.22)
    f.append(blob('steer_guard', (0, r + 0.2, wb / 2 + 0.04), (0.16, 0.14, 0.42), M['paint'], 14))
    # floorboard, tunnel, rear body, seat, grab rail
    Bx('floor', (0.36, 0.05, 0.52), (0, 0.3, 0.12), M['matte'], bev=0.015)
    Bx('floorMat', (0.3, 0.01, 0.46), (0, 0.33, 0.12), M['black'])
    blob('rearBody', (0, 0.56, -0.32), (0.42, 0.46, 0.9), M['paint'], 18)
    Bx('underBody', (0.3, 0.2, 0.5), (0, 0.38, -0.2), M['matte'], bev=0.04)
    Bx('seat', (0.32, 0.1, 0.66), (0, 0.79, -0.27), M['seat'], rx=-0.03, bev=0.04)
    T('grab', [(-0.14, 0.84, -0.55), (-0.14, 0.86, -0.72), (0, 0.87, -0.78), (0.14, 0.86, -0.72), (0.14, 0.84, -0.55)], 0.012, M['alu'], 4)
    Bx('tailLamp', (0.22, 0.05, 0.04), (0, 0.7, -0.79), M['tail'], bev=0.01)
    Bx('plateR', (0.18, 0.1, 0.01), (0, 0.55, -0.79), M['plate'], rx=-0.1)
    for s in (-1, 1):
        Bx(f'indR{s}', (0.05, 0.03, 0.03), (s * 0.17, 0.7, -0.77), M['amber'])
    # engine/transmission unit on the left, exhaust on the right
    Bx('cvt', (0.1, 0.16, 0.5), (-0.12, r + 0.04, -0.35), M['engine'], bev=0.03)
    Cx('muffler', 0.05, 0.05, 0.34, (0.14, r + 0.04, -0.45), M['black'], 'z', 12)
    Cx('shield', 0.055, 0.055, 0.2, (0.15, r + 0.06, -0.43), M['alu'], 'z', 12)
    T('stand', [(0.1, 0.12, -0.02), (0.12, 0.03, -0.12)], 0.01, M['black'], 3)
    finish('scooter')


def cycle():
    """Hero/Atlas style city bicycle: diamond frame, mudguards, carrier, chain set."""
    reset(); mats()
    wb, r = 1.05, 0.34
    wheel('wheelF', wb / 2, r, 0.04, 'cycle')
    wheel('wheelR', -wb / 2, r, 0.04, 'cycle')
    zf = wb / 2
    bb = (0, 0.3, -0.05)
    head_lo, head_hi, seat_top = (0, 0.66, 0.36), (0, 0.84, 0.32), (0, 0.9, -0.24)
    T('down', [bb, head_lo], 0.018, M['paint'], 6)
    T('top', [head_hi, (0, 0.85, -0.2)], 0.016, M['paint'], 6)
    T('seatTube', [bb, seat_top], 0.017, M['paint'], 6)
    for s in (-1, 1):
        T(f'chainStay{s}', [(s * 0.03, 0.3, -0.05), (s * 0.06, r, -wb / 2)], 0.011, M['paint'], 5)
        T(f'seatStay{s}', [(s * 0.025, 0.85, -0.2), (s * 0.06, r, -wb / 2)], 0.01, M['paint'], 5)
        T(f'crank{s}', [(s * 0.06, 0.3, -0.05), (s * 0.08, 0.3 - s * 0.17, -0.05 + s * 0.02)], 0.009, M['chrome'], 4)
        Bx(f'pedal{s}', (0.09, 0.02, 0.05), (s * 0.12, 0.3 - s * 0.17, -0.05 + s * 0.02), M['black'])
        T(f'carrierStay{s}', [(s * 0.06, r + 0.02, -wb / 2), (s * 0.08, 0.76, -0.5)], 0.007, M['black'], 3)
    Cx('chainring', 0.1, 0.1, 0.008, (0.05, 0.3, -0.05), M['chrome'], 'x', 24)
    T('chain', [(0.05, 0.4, -0.05), (0.05, r + 0.04, -wb / 2), (0.05, r - 0.04, -wb / 2), (0.05, 0.2, -0.05)], 0.004, M['matte'], 3)
    Cx('headTube', 0.024, 0.024, 0.2, (0, 0.75, 0.34), M['paint'], 'y', 10)
    Bx('carrier', (0.16, 0.012, 0.36), (0, 0.76, -0.45), M['black'])
    Bx('saddle', (0.15, 0.05, 0.26), (0, 0.95, -0.27), M['seat'], bev=0.02)
    for sx in (-0.05, 0.05):
        Cx(f'spring{sx}', 0.012, 0.012, 0.05, (sx, 0.91, -0.33), M['chrome'], 'y', 6)
    T('rearGuard', [(0, r + 0.33, -wb / 2 + 0.25), (0, r + 0.37, -wb / 2), (0, r + 0.25, -wb / 2 - 0.28)], 0.02, M['black'], 3)
    Bx('reflector', (0.05, 0.03, 0.01), (0, r + 0.28, -wb / 2 - 0.27), M['tail'])
    st = [T('steer_fork', [(0, r, zf), (0, 0.6, zf - 0.13), (0, 0.66, 0.36)], 0.014, M['paint'], 5),
          T('steer_stem', [(0, 0.66, 0.36), (0, 0.96, 0.3)], 0.014, M['chrome'], 5),
          T('steer_bar', [(-0.3, 1.0, 0.22), (-0.15, 0.99, 0.3), (0, 0.98, 0.32), (0.15, 0.99, 0.3), (0.3, 1.0, 0.22)], 0.011, M['chrome'], 4),
          T('steer_frontGuard', [(0, r + 0.33, zf - 0.2), (0, r + 0.37, zf), (0, r + 0.3, zf + 0.2)], 0.02, M['black'], 3),
          Cx('steer_bell', 0.025, 0.025, 0.02, (-0.18, 1.01, 0.3), M['chrome'], 'y', 10),
          Cx('steer_lamp', 0.035, 0.03, 0.05, (0, 0.92, 0.39), M['lamp'], 'z', 10)]
    for s in (-1, 1):
        st.append(Cx(f'steer_grip{s}', 0.016, 0.016, 0.1, (s * 0.27, 1.0, 0.23), M['matte'], 'x', 8))
    finish('cycle')


if __name__ == '__main__':
    for fn in (duke, guerrilla, scooter, cycle):
        fn()
        print(fn.__name__, os.path.getsize(os.path.join(OUT, fn.__name__ + '.glb')), 'bytes')
