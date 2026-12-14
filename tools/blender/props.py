"""Campus street props modelled in Blender (bpy 5.x as a Python module) and exported as glTF binaries.

    python3 tools/blender/props.py            # writes public/models/{lamp,bench,bins}.glb

Every prop is built from code so it can be regenerated and tweaked; units are metres, +Y up after export.
Mesh object names are read by src/world/props.js: 'head' is the lamp's lens (it glows at night), everything
else is drawn with the material it carries. References: campus photos (2025-26) for the black cast-frame
benches with wooden slats, the grey octagonal LED street lights and the green/blue twin waste bins.
"""
import math, os, bpy, bmesh

OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'public', 'models')


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*[c ** 2.2 for c in rgb], 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def obj_from_bm(name, bm, material):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(material)
    return ob


def bevel(ob, w=0.01, seg=2):
    m = ob.modifiers.new('bevel', 'BEVEL'); m.width = w; m.segments = seg; m.limit_method = 'ANGLE'
    return ob


def box(name, size, loc, material, rot=(0, 0, 0), bev=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    ob = obj_from_bm(name, bm, material); ob.location = loc; ob.rotation_euler = rot
    return bevel(ob, bev) if bev else ob


def cyl(name, r1, r2, h, loc, material, seg=8, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    ob = obj_from_bm(name, bm, material); ob.location = loc; ob.rotation_euler = rot
    return ob


def tube(name, pts, r, material, seg=8):
    """A bent tube along a poly-bezier through pts (Blender coords, Z up)."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 2
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.resolution_u = seg
    ob = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material)
    return ob


def join(name, obs):
    """Apply modifiers, convert curves, and join into one mesh object called name."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name; ob.data.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def export(fname):
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, fname), export_format='GLB', export_apply=True,
                              export_yup=True, export_normals=True, export_materials='EXPORT', export_cameras=False,
                              export_lights=False, export_animations=False)


# Blender is Z-up; glTF export turns it into Y-up with Blender -Y becoming +Z. Props face +Z in the game,
# so "front" here is -Y.

def lamp():
    reset()
    grey = mat('pole', (0.48, 0.5, 0.53), 0.5, 0.6)
    dark = mat('housing', (0.2, 0.21, 0.22), 0.45, 0.4)
    lens = mat('lens', (0.85, 0.85, 0.8), 0.2)
    parts = [
        cyl('plate', 0.26, 0.26, 0.05, (0, 0, 0.025), grey, 8),
        cyl('flange', 0.17, 0.12, 0.7, (0, 0, 0.4), grey, 8),
        cyl('shaft', 0.105, 0.06, 7.6, (0, 0, 4.0), grey, 8),
        tube('arm', [(0, 0, 7.55), (0, -0.35, 7.92), (0, -1.25, 8.02)], 0.035, grey),
        box('body', (0.34, 0.78, 0.1), (0, -1.55, 7.98), dark, (math.radians(-5), 0, 0), 0.03),
        box('fins', (0.22, 0.5, 0.04), (0, -1.5, 8.05), dark, (math.radians(-5), 0, 0)),
    ]
    join('pole', parts)
    join('head', [box('lens', (0.28, 0.66, 0.02), (0, -1.57, 7.92), lens, (math.radians(-5), 0, 0))])
    export('lamp.glb')


def bench():
    reset()
    iron = mat('iron', (0.22, 0.23, 0.24), 0.55, 0.5)
    wood = mat('wood', (0.6, 0.42, 0.27), 0.7)
    parts = []
    # Cast end frames: a side profile (Y depth, Z height) extruded 6 cm in X.
    prof = [(0.26, 0.0), (0.2, 0.0), (0.14, 0.38), (-0.18, 0.38), (-0.22, 0.0), (-0.28, 0.0), (-0.24, 0.42),
            (-0.3, 0.88), (-0.25, 0.88), (-0.19, 0.46), (0.2, 0.44), (0.24, 0.62), (0.28, 0.6)]
    frames = []
    for x in (-0.82, 0.82):
        bm = bmesh.new()
        vs = [bm.verts.new((x - 0.03, -y, z)) for y, z in prof]
        f = bm.faces.new(vs); bmesh.ops.recalc_face_normals(bm, faces=[f])
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0.06, 0, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        frames.append(bevel(obj_from_bm(f'frame{x}', bm, iron), 0.006))
        # Armrest pad.
        frames.append(box(f'arm{x}', (0.07, 0.5, 0.035), (x, -0.02, 0.62), iron, bev=0.01))
    join('iron', frames)
    for i, y in enumerate((-0.17, -0.085, 0.0, 0.085, 0.17)):
        parts.append(box(f'seat{i}', (1.86, 0.072, 0.034), (0, -y, 0.44), wood, bev=0.008))
    for i, (y, z) in enumerate(((0.21, 0.54), (0.235, 0.66), (0.26, 0.78))):
        parts.append(box(f'back{i}', (1.86, 0.03, 0.09), (0, y, z), wood, (math.radians(14), 0, 0), 0.008))
    join('wood', parts)
    export('bench.glb')


def bins():
    reset()
    steel = mat('steel', (0.62, 0.64, 0.66), 0.35, 0.8)
    green = mat('green', (0.15, 0.48, 0.24), 0.5)
    blue = mat('blue', (0.12, 0.33, 0.64), 0.5)
    frame = []
    for x in (-0.5, 0.5):
        frame.append(cyl(f'post{x}', 0.03, 0.03, 0.95, (x, 0, 0.475), steel, 8))
    frame.append(tube('rail', [(-0.5, 0, 0.9), (0, 0, 0.92), (0.5, 0, 0.9)], 0.02, steel))
    join('steel', frame)
    for name, m, x in (('green', green, -0.24), ('blue', blue, 0.24)):
        body = cyl(f'{name}Body', 0.2, 0.23, 0.6, (x, 0, 0.55), m, 16)
        rim = cyl(f'{name}Rim', 0.245, 0.245, 0.04, (x, 0, 0.87), m, 16)
        join(name, [body, rim])
    export('bins.glb')


if __name__ == '__main__':
    lamp(); bench(); bins()
    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)), 'bytes')
