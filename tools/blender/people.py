"""Student body parts modelled in Blender (bpy 5.x as a Python module), exported as one glTF binary.

    python3 tools/blender/people.py           # writes public/models/people.glb

The crowd and the player are posed from parts (torso, arms, legs, feet, head, hair, bag), so each part is its own
object, named as in src/npc.js PARTS, with its pivot where the procedural box had it: the torso and hoodie on the
hips, a sleeve or thigh hanging down -Y from the shoulder or hip, the foot from the ankle, the head at its centre.
Limbs are lofted through rounded sections (shoulder, elbow, wrist, hand; hip, knee, calf, ankle), so they read as
arms and legs instead of boxes while keeping the same extents. Colours: everything but the head is white and is
dyed per student; the head carries its own colours (white skin is dyed, eyes, brows and lips keep theirs).
"""
import math, os, sys, bpy, bmesh

sys.path.insert(0, os.path.dirname(__file__))
from props import OUT, reset, mat, obj_from_bm, export, join  # noqa: E402


def B(x, y, z):
    return (x, -z, y)


def loft(name, secs, material, n=8, p=2.4, axis='y', cap=True):
    """Loft rounded sections. axis 'y': secs are (y, half-x, half-z, z-offset); axis 'z': (z, half-x, half-y, y-offset)."""
    bm = bmesh.new(); rings = []
    for s in secs:
        t, a, b = s[0], s[1], s[2]; off = s[3] if len(s) > 3 else 0.0
        ring = []
        for k in range(n):
            th = 2 * math.pi * k / n
            c, sn = math.cos(th), math.sin(th)
            u = a * math.copysign(abs(c) ** (2 / p), c)
            v = b * math.copysign(abs(sn) ** (2 / p), sn)
            ring.append(bm.verts.new(B(u, t, v + off) if axis == 'y' else B(u, v + off, t)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            f = bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k])); f.smooth = True
    if cap:
        for ring in (rings[0], rings[-1]):
            bm.faces.new(ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material)


def blob(name, r, scale, loc, material, seg=12, rings=8, cut=None):
    """A UV sphere, scaled, optionally keeping only verts above `cut` (local, before scaling)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    if cut is not None:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut], context='VERTS')
    for f in bm.faces:
        f.smooth = True
    for v in bm.verts:
        v.co.x *= scale[0]; v.co.y *= scale[2]; v.co.z *= scale[1]
    ob = obj_from_bm(name, bm, material); ob.location = B(*loc)
    return ob


def rbox(name, size, loc, material, bev=0.02, seg=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size[0], size[2], size[1]), verts=bm.verts)
    ob = obj_from_bm(name, bm, material); ob.location = B(*loc)
    if bev:
        m = ob.modifiers.new('bevel', 'BEVEL'); m.width = bev; m.segments = seg
    return ob


def main():
    reset()
    W = mat('dye', (1, 1, 1), 0.8)
    skin = mat('skin', (1, 1, 1), 0.7)
    eye = mat('eye', (0.05, 0.05, 0.055), 0.3)
    brow = mat('brow', (0.24, 0.17, 0.12), 0.8)
    lip = mat('lip', (0.62, 0.36, 0.33), 0.6)
    nos = mat('nose', (0.9, 0.82, 0.76), 0.7)

    # Torso on the hips: waist, belly, chest, shoulders, collar (fits the 0.42 x 0.5 x 0.22 box at y 0.32).
    t = loft('torso_shell', [(0.07, 0.16, 0.095), (0.3, 0.17, 0.108, 0.006), (0.42, 0.2, 0.112, 0.008),
                             (0.52, 0.205, 0.098), (0.575, 0.15, 0.075), (0.61, 0.07, 0.055)], W, n=10, p=2.8)
    join('torso', [t])

    # Hoodie: roomier body, hood resting behind the neck, kangaroo pocket and drawstrings.
    h = loft('hoodie_shell', [(0.03, 0.2, 0.128), (0.38, 0.22, 0.138, 0.005), (0.51, 0.235, 0.128),
                              (0.575, 0.17, 0.095), (0.61, 0.085, 0.068)], W, n=10, p=2.8)
    hood = blob('hood', 0.15, (1.0, 0.75, 0.55), (0, 0.5, -0.125), W, seg=8, rings=6)  # lying folded on the upper back
    pocket = rbox('pouch', (0.24, 0.11, 0.03), (0, 0.15, 0.13), W, 0)
    join('hoodie', [h, hood, pocket])

    # Arms hang from the shoulder along -Y.
    join('sleeve', [loft('sleeve_l', [(0.01, 0.058, 0.064), (-0.08, 0.062, 0.066), (-0.28, 0.05, 0.054)], W, p=2.2)])
    join('fore', [loft('fore_l', [(0.0, 0.047, 0.05), (-0.08, 0.045, 0.048), (-0.25, 0.03, 0.032),
                                  (-0.31, 0.042, 0.02), (-0.36, 0.022, 0.012)], skin, p=2.2)])

    # Legs hang from the hip along -Y; the shin carries the calf behind and narrows to the ankle.
    join('thigh', [loft('thigh_l', [(0.02, 0.078, 0.084), (-0.1, 0.08, 0.086, 0.004), (-0.44, 0.058, 0.064)], W, p=2.3)])
    join('shin', [loft('shin_l', [(0.0, 0.058, 0.064), (-0.12, 0.06, 0.07, -0.006), (-0.36, 0.044, 0.05), (-0.42, 0.046, 0.052)], W, p=2.3)])

    # Sneaker from the ankle: heel, instep, toe box, slight toe spring, flat sole.
    join('foot', [loft('shoe', [(-0.07, 0.045, 0.032, -0.03), (0.03, 0.06, 0.04, -0.028),
                                (0.12, 0.054, 0.028, -0.038), (0.175, 0.025, 0.016, -0.038)], W, n=8, p=3.2, axis='z')])

    # Backpack: padded main body, front pocket, top handle.
    bag = rbox('pack_body', (0.32, 0.4, 0.14), (0, 0.28, -0.2), W, 0.045, 1)
    bp = rbox('pack_pocket', (0.24, 0.16, 0.05), (0, 0.18, -0.285), W, 0)
    join('bag', [bag, bp])
    join('hipbag', [rbox('hip_body', (0.12, 0.18, 0.08), (0, 0, 0), W, 0.025, 1)])

    # Hair: a cap with a fringe, and long hair falling behind.
    cap = blob('cap', 0.14, (1.0, 1.06, 1.08), (0, 0.03, -0.012), W, seg=10, rings=7, cut=-0.03)
    fringe = rbox('fringe', (0.17, 0.03, 0.025), (0, 0.095, 0.098), W, 0)
    join('hair', [cap, fringe])
    join('hairL', [rbox('long', (0.21, 0.32, 0.12), (0, -0.03, -0.085), W, 0.05, 1), blob('crown', 0.142, (1.0, 1.05, 1.08), (0, 0.03, -0.015), W, seg=10, rings=7, cut=-0.03)])

    # Head: skull narrowing to the jaw, ears, nose, eyes, brows and lips. Faces +Z.
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.13)
    for v in bm.verts:
        y = v.co.z
        if y < 0.0:
            k = 1 - 0.28 * min(1, -y / 0.13)
            v.co.x *= k
        v.co.z *= 1.12
    for f in bm.faces:
        f.smooth = True
    skull = obj_from_bm('skull', bm, skin)
    ears = [rbox(f'ear{s}', (0.02, 0.06, 0.04), (s * 0.128, 0.0, -0.005), skin, 0) for s in (-1, 1)]
    nose = rbox('nosetip', (0.026, 0.045, 0.03), (0, -0.01, 0.125), nos, 0)
    eyes = [rbox(f'eye{s}', (0.034, 0.02, 0.02), (s * 0.042, 0.02, 0.112), eye, 0) for s in (-1, 1)]
    brows = [rbox(f'brow{s}', (0.045, 0.012, 0.016), (s * 0.044, 0.052, 0.112), brow, 0) for s in (-1, 1)]
    lips = rbox('lips', (0.05, 0.014, 0.02), (0, -0.058, 0.108), lip, 0)
    join('head', [skull] + ears + [nose] + eyes + brows + [lips])
    export('people.glb')


if __name__ == '__main__':
    main()
    print('people.glb', os.path.getsize(os.path.join(OUT, 'people.glb')), 'bytes')
