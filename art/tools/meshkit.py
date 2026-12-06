"""Small mesh-building helpers shared by the art generators (Blender 5.3 / bpy).

Conventions: metres, Z up, models face +Y in Blender (the glTF exporter turns +Y into
Godot's -Z, which is "forward" in the game). Faces are flat-shaded.
"""
import math

import bpy  # noqa: I001  (bpy first: bmesh and mathutils need it when run as a module)
import bmesh
from mathutils import Matrix, Vector

TAU = math.tau


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(hexcol):
    c = [int(hexcol[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def material(name, hexcol, rough=0.7, metallic=0.0, double_sided=False):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    col = (*srgb(hexcol), 1.0)
    m.diffuse_color = col
    m.use_backface_culling = not double_sided
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
    return m


def obj_from_bm(bm, name, mat, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def transform_bm(bm, mat4):
    bmesh.ops.transform(bm, matrix=mat4, verts=bm.verts)


def box(name, center, size, mat, rot=None, bevel=0.0):
    """Axis-aligned box (optionally rotated by a 3x3/4x4 Matrix about its centre, optionally bevelled)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    transform_bm(bm, Matrix.Diagonal((*size, 1.0)))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    if rot is not None:
        transform_bm(bm, rot.to_4x4())
    transform_bm(bm, Matrix.Translation(Vector(center)))
    return obj_from_bm(bm, name, mat)


def cylinder(name, center, r1, r2, depth, mat, axis="Z", segments=16, rot=None):
    """Cylinder or cone (r2 = top radius) along X, Y or Z, centred on `center`."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=depth)
    if axis == "X":
        transform_bm(bm, Matrix.Rotation(math.pi / 2, 4, "Y"))
    elif axis == "Y":
        transform_bm(bm, Matrix.Rotation(-math.pi / 2, 4, "X"))
    if rot is not None:
        transform_bm(bm, rot.to_4x4())
    transform_bm(bm, Matrix.Translation(Vector(center)))
    return obj_from_bm(bm, name, mat)


def sphere(name, center, radius, mat, squash=(1, 1, 1), subdiv=2, jitter=0.0, rng=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    for v in bm.verts:
        k = 1 + (rng.uniform(-jitter, jitter) if rng and jitter else 0)
        v.co = Vector((v.co.x * squash[0] * k, v.co.y * squash[1] * k, v.co.z * squash[2] * k)) + Vector(center)
    return obj_from_bm(bm, name, mat)


def bez(p0, p1, p2, n):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [p0 * (1 - t) ** 2 + p1 * 2 * (1 - t) * t + p2 * t * t for t in (i / (n - 1) for i in range(n))]


def tube(name, pts, radii, sides, mat, cap=True):
    """Tapered tube along a polyline (parallel-transport frames, so no twisting)."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new()
    rings = []
    t0 = (pts[1] - pts[0]).normalized()
    a = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
    n = t0.cross(a).normalized()
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = (n - t * n.dot(t)).normalized()
        b = t.cross(n)
        rings.append([bm.verts.new(p + (n * math.cos(k / sides * TAU) + b * math.sin(k / sides * TAU)) * radii[i])
                      for k in range(sides)])
    for i in range(len(rings) - 1):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, mat)


def quad_panel(name, corners, mat, subdiv=1, wave=None):
    """A flat 4-corner panel (e.g. a flag), optionally subdivided and displaced by wave(u, v) -> Vector."""
    c = [Vector(p) for p in corners]
    n = subdiv + 1
    bm = bmesh.new()
    grid = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            u, v = i / n, j / n
            p = c[0].lerp(c[1], u).lerp(c[3].lerp(c[2], u), v)
            if wave:
                p = p + wave(u, v)
            row.append(bm.verts.new(p))
        grid.append(row)
    for j in range(n):
        for i in range(n):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    return obj_from_bm(bm, name, mat)


def join(parts, name):
    root = parts[0]
    with bpy.context.temp_override(active_object=root, selected_editable_objects=parts, selected_objects=parts):
        bpy.ops.object.join()
    root.name = name
    root.data.name = name
    return root


def empty(name):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(e)
    return e


def parent(child, par):
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()


def set_origin(obj, point):
    """Move an object's origin to `point` (world space) without moving its geometry."""
    p = Vector(point)
    obj.data.transform(Matrix.Translation(-p))
    obj.location = obj.location + p


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)
