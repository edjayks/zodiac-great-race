"""Generates the roadside trees and bushes as stylised low-poly models.

    WARNING: re-running this overwrites art/props/tree_*.blend and bush_*.blend,
    including any hand edits. After the first run, treat the .blend files as the
    source and edit them in Blender instead.

Run with Blender 5.3 (or the `bpy` Python module):
    blender --background --python art/tools/generate_vegetation.py

It writes one .blend per kind of plant into art/props/ (each holding its
variants as separate objects) and exports every variant to
assets/props/models/<name>.glb for Godot (same as art/tools/export_glb.py).

Conventions (see design/PRD.md, Asset conventions): metres, Z-up in Blender
(exported Y-up), origin at the base of the trunk on the ground, flat-shaded
faces, plain colour materials only.
"""
import math
import os
import random
import sys

import bpy  # noqa: I001  (bpy first: bmesh and mathutils need it when run as a module)
import bmesh
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ART = os.path.join(ROOT, "art", "props")
OUT = os.path.join(ROOT, "assets", "props", "models")
sys.path.insert(0, os.path.dirname(__file__))
from export_glb import export_objects  # noqa: E402

TAU = math.tau


# ---------- helpers ----------

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(hexcol):
    c = [int(hexcol[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def material(name, hexcol, rough=0.85):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        try:
            m.use_nodes = True
        except Exception:
            pass
    col = (*srgb(hexcol), 1.0)
    m.diffuse_color = col
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = rough
    return m


def obj_from_bm(bm, name, mat):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def bez(p0, p1, p2, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(p0 * (1 - t) ** 2 + p1 * 2 * (1 - t) * t + p2 * t * t)
    return out


def tube(name, pts, radii, sides, mat, rng):
    """A tapered tube along pts (parallel-transport frames, so no twisting)."""
    bm = bmesh.new()
    rings = []
    t0 = (pts[1] - pts[0]).normalized()
    a = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
    n = t0.cross(a).normalized()
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = (n - t * n.dot(t)).normalized()
        b = t.cross(n)
        ring = []
        for k in range(sides):
            ang = k / sides * TAU
            r = radii[i] * (1 + rng.uniform(-0.08, 0.08))
            ring.append(bm.verts.new(p + (n * math.cos(ang) + b * math.sin(ang)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, mat)


def blob(name, center, radius, mat, rng, squash=(1.0, 1.0, 0.85), subdiv=3, jitter=0.16):
    """A lumpy, faceted foliage clump."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    for v in bm.verts:
        k = 1 + rng.uniform(-jitter, jitter)
        v.co = Vector((v.co.x * squash[0] * k, v.co.y * squash[1] * k, v.co.z * squash[2] * k)) + center
    return obj_from_bm(bm, name, mat)


def join(parts, name):
    root = parts[0]
    with bpy.context.temp_override(active_object=root, selected_editable_objects=parts, selected_objects=parts):
        bpy.ops.object.join()
    root.name = name
    root.data.name = name
    return root


def on_surface(rng, center, radius, squash, z_min=-0.2):
    """A random point on a squashed sphere, skipping the underside."""
    while True:
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(z_min, 1)))
        if 0.2 < d.length <= 1:
            d.normalize()
            return center + Vector((d.x * squash[0], d.y * squash[1], d.z * squash[2])) * radius


# ---------- plants ----------

def taper(r0, r1, n):
    return [r0 + (r1 - r0) * (i / (n - 1)) ** 0.8 for i in range(n)]


def trunk_and_branches(rng, height, branches, spread, rise, bark, base_r=0.32, sides=10, twigs=2):
    lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0))
    pts = bez(Vector((0, 0, 0)), Vector((0, 0, height * 0.5)) + lean * 0.3, Vector((0, 0, height)) + lean, 9)
    radii = taper(base_r, base_r * 0.52, 9)
    radii[0] *= 1.35                     # flared root
    radii[1] *= 1.12
    parts = [tube("Trunk", pts, radii, sides, bark, rng)]
    top = pts[-1]
    tips = []
    start = rng.uniform(0, TAU)
    for i in range(branches):
        ang = start + i / branches * TAU + rng.uniform(-0.35, 0.35)
        L = rng.uniform(*spread)
        up = rng.uniform(*rise)
        d = Vector((math.cos(ang), math.sin(ang), 0))
        tip = top + d * L + Vector((0, 0, up))
        bp = bez(top - Vector((0, 0, 0.25)), top + d * L * 0.35 + Vector((0, 0, up * 0.85)), tip, 7)
        r = base_r * 0.5
        parts.append(tube("Branch%d" % i, bp, taper(r, r * 0.3, 7), 8, bark, rng))
        tips.append(tip)
        for t in range(twigs):
            k = rng.uniform(0.45, 0.75)
            root = bp[int(k * (len(bp) - 1))]
            side = d.cross(Vector((0, 0, 1))) * (1 if t % 2 else -1)
            twig_tip = root + (side * rng.uniform(0.5, 0.9) + d * 0.3 + Vector((0, 0, rng.uniform(0.4, 0.8))))
            tp = bez(root, root.lerp(twig_tip, 0.5) + Vector((0, 0, 0.15)), twig_tip, 4)
            parts.append(tube("Twig%d_%d" % (i, t), tp, taper(r * 0.42, r * 0.18, 4), 6, bark, rng))
    return parts, top, tips


def tree_blossom(seed, name):
    """Plum/peach blossom tree (梅花/桃花): crooked dark trunk and branches with
    many small pink flower clusters, so the branches show through the crown."""
    rng = random.Random(seed)
    bark = material("Bark Dark", "4a3329", 0.95)
    pinks = [material("Blossom Deep", "e2669a"), material("Blossom Pink", "f08fb6"), material("Blossom Light", "f8c2d7")]
    white = material("Blossom White", "fff1f5")
    parts, top, tips = trunk_and_branches(rng, rng.uniform(2.1, 2.6), 4, (1.5, 2.2), (0.8, 1.5), bark, base_r=0.34)
    clusters = []
    for tip in tips:
        clusters.append(tip)
        mid = top.lerp(tip, rng.uniform(0.45, 0.65)) + Vector((0, 0, 0.35))
        clusters.append(mid)
    clusters.append(top + Vector((0, 0, 1.5)))
    clusters.append(top + Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 2.1)))
    for j, c in enumerate(clusters):
        r = rng.uniform(0.62, 0.85) if j % 2 else rng.uniform(0.8, 1.0)
        parts.append(blob("Bloom%d" % j, c + Vector((0, 0, 0.1)), r, pinks[j % 3], rng, (1.15, 1.15, 0.8), jitter=0.2))
    for j in range(9):
        c = clusters[rng.randrange(len(clusters))] + Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0.2, 0.6)))
        parts.append(blob("Petals%d" % j, c, rng.uniform(0.25, 0.35), white if j % 2 else pinks[2], rng, (1, 1, 0.85), subdiv=2))
    return join(parts, name)


def tree_mandarin(seed, name):
    """Mandarin orange tree (柑): short trunk, dense dark dome, bright fruit."""
    rng = random.Random(seed)
    bark = material("Bark", "6b4a33", 0.95)
    dark = material("Leaf Dark", "2a6f34")
    mid = material("Leaf Mid", "3b8a3c")
    fruit = material("Mandarin", "f58a1f", 0.55)
    h = rng.uniform(1.0, 1.3)
    parts, top, tips = trunk_and_branches(rng, h, 3, (0.5, 0.8), (0.5, 0.8), bark, base_r=0.24)
    core = Vector((0, 0, h + 1.35))
    sq = (1.08, 1.08, 0.95)
    parts.append(blob("Crown", core, 1.45, dark, rng, sq, jitter=0.1))
    for j in range(5):
        ang = j / 5 * TAU + rng.uniform(-0.3, 0.3)
        c = core + Vector((math.cos(ang) * 0.95, math.sin(ang) * 0.95, rng.uniform(-0.45, 0.35)))
        parts.append(blob("Clump%d" % j, c, rng.uniform(0.75, 0.95), mid if j % 2 else dark, rng, (1, 1, 0.9), jitter=0.12))
    for j in range(18):
        p = on_surface(rng, core, 1.48, (1.08, 1.08, 0.95), z_min=-0.4)
        parts.append(blob("Fruit%d" % j, p, 0.19, fruit, rng, (1, 1, 0.92), subdiv=2, jitter=0.05))
    return join(parts, name)


def tree_green(seed, name):
    """Broad shade tree, like the angsana and rain trees on Malaysian roads."""
    rng = random.Random(seed)
    bark = material("Bark Grey", "6d5a4a", 0.95)
    greens = [material("Leaf Deep", "2e7a35"), material("Leaf", "3f9440"), material("Leaf Light", "5aa646")]
    parts, top, tips = trunk_and_branches(rng, rng.uniform(2.6, 3.2), 4, (1.5, 2.1), (0.8, 1.3), bark, base_r=0.34)
    centers = tips + [top + Vector((0, 0, 1.5)), top.lerp(tips[0], 0.5).lerp(tips[1], 0.5) + Vector((0, 0, 1.1))]
    for j, c in enumerate(centers):
        parts.append(blob("Canopy%d" % j, c + Vector((0, 0, 0.25)), rng.uniform(1.15, 1.45), greens[j % 3], rng, (1.2, 1.2, 0.62)))
    return join(parts, name)


def bush_green(seed, name):
    rng = random.Random(seed)
    greens = [material("Bush Deep", "2f7a36"), material("Bush", "45953f"), material("Bush Light", "62ad4c")]
    parts = []
    for j in range(3):
        ang = j / 3 * TAU + rng.uniform(-0.4, 0.4)
        c = Vector((math.cos(ang) * 0.45, math.sin(ang) * 0.45, 0.45 + rng.uniform(0, 0.15)))
        parts.append(blob("Leaves%d" % j, c, rng.uniform(0.55, 0.75), greens[j], rng, (1.1, 1.1, 0.8)))
    parts.append(blob("Top", Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0.85)), 0.55, greens[2], rng, (1.05, 1.05, 0.8)))
    return join(parts, name)


def bush_flowering(seed, name):
    """Bougainvillea-style bush with magenta and red flower clusters."""
    rng = random.Random(seed)
    leaf = material("Bush", "45953f")
    deep = material("Bush Deep", "2f7a36")
    flowers = [material("Flower Magenta", "d6246e", 0.7), material("Flower Red", "e0281f", 0.7)]
    parts = []
    for j in range(3):
        ang = j / 3 * TAU + rng.uniform(-0.4, 0.4)
        c = Vector((math.cos(ang) * 0.4, math.sin(ang) * 0.4, 0.5 + rng.uniform(0, 0.2)))
        parts.append(blob("Leaves%d" % j, c, rng.uniform(0.55, 0.72), leaf if j % 2 else deep, rng, (1.1, 1.1, 0.85)))
    for j in range(22):
        p = on_surface(rng, Vector((0, 0, 0.55)), 0.9, (1.15, 1.15, 0.85), z_min=-0.1)
        parts.append(blob("Flowers%d" % j, p, rng.uniform(0.16, 0.22), flowers[j % 2], rng, (1, 1, 0.75), subdiv=2, jitter=0.12))
    return join(parts, name)


KINDS = {
    "tree_blossom": [(tree_blossom, 11, "TreeBlossomA"), (tree_blossom, 27, "TreeBlossomB")],
    "tree_mandarin": [(tree_mandarin, 8, "TreeMandarinA"), (tree_mandarin, 88, "TreeMandarinB")],
    "tree_green": [(tree_green, 3, "TreeGreenA"), (tree_green, 72, "TreeGreenB")],
    "bush_green": [(bush_green, 5, "BushGreenA"), (bush_green, 15, "BushGreenB")],
    "bush_flowering": [(bush_flowering, 9, "BushFlowering")],
}


def main():
    os.makedirs(ART, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for kind, variants in KINDS.items():
        reset()
        objs = []
        for i, (fn, seed, name) in enumerate(variants):
            o = fn(seed, name)
            o.location.x = i * 8.0          # side by side in the .blend for easy editing
            objs.append(o)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ART, kind + ".blend"))
        export_objects(objs, OUT)
        tris = [sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs]
        print("%s: %s triangles" % (kind, tris))


if __name__ == "__main__":
    main()
