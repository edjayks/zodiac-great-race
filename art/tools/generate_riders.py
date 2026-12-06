"""Generates the rider characters, each in a Lunar New Year outfit.

    WARNING: re-running this overwrites art/characters/<id>_rider.blend, including hand edits.
    After the first run, treat the .blend files as the source and edit them in Blender.

Run with Blender 5.3 (or the `bpy` Python module):
    blender --background --python art/tools/generate_riders.py -- goat

Each rider is one .blend in art/characters/ holding an empty named <Id>Rider with two meshes:
    Torso   the body and outfit (casts a shadow)
    Skull   the head with its face, ears, horns and headwear (casts a shadow)
The rider sits in the kart: Blender origin = the kart's RiderMount, +Y forward, Z up, the seat
(kart floor) at about 0.62 m. Exports go to assets/characters/models/<id>_rider.glb.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import meshkit as mk  # noqa: E402
import sdfkit as sdf  # noqa: E402
import numpy as np  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from export_glb import export_objects  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ART = os.path.join(ROOT, "art", "characters")
OUT = os.path.join(ROOT, "assets", "characters", "models")
TAU = math.tau


# ---------- helpers ----------

def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def ell(name, center, radii, mat, rot=None, subdiv=3):
    """Smooth ellipsoid, optionally rotated (3x3 Matrix) about its centre."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    mk.transform_bm(bm, Matrix.Diagonal((*radii, 1.0)))
    if rot is not None:
        mk.transform_bm(bm, rot.to_4x4())
    mk.transform_bm(bm, Matrix.Translation(Vector(center)))
    return smooth(mk.obj_from_bm(bm, name, mat))


def surf(center, radii, d):
    """The point on an ellipsoid's surface in direction d."""
    d = Vector(d).normalized()
    k = 1.0 / math.sqrt(sum((d[i] / radii[i]) ** 2 for i in range(3)))
    return Vector(center) + d * k


def lathe(name, profile, mat, center=(0, 0), segs=40, sy=1.0, radius_fn=None):
    """Surface of revolution around Z from a profile of (radius, z); radius_fn(theta, r) can shape it."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for i in range(segs):
            a = i / segs * TAU
            rr = radius_fn(a, r) if radius_fn else r
            ring.append(bm.verts.new((center[0] + math.sin(a) * rr, center[1] + math.cos(a) * rr * sy, z)))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for i in range(segs):
            a, b = rings[j], rings[j + 1]
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return smooth(mk.obj_from_bm(bm, name, mat))


def ring(name, center, r, z, tube_r, mat, sy=1.0, segs=40, sides=8):
    pts = [(center[0] + math.sin(a) * r, center[1] + math.cos(a) * r * sy, z)
           for a in (i / segs * TAU for i in range(segs + 1))]
    return smooth(mk.tube(name, pts, [tube_r] * len(pts), sides, mat, cap=False))


def lobed_collar(name, center, r_in, r_out, lobes, lobe_depth, z_top, slope, mat, phase=0.0,
                 thick=0.03, segs=96):
    """A cloud collar (云肩): a lobed, gently sloping cape around the shoulders."""
    def rad(a):
        c = max(0.0, math.cos(lobes * (a + phase)))
        return r_out - lobe_depth + lobe_depth * c ** 0.5

    def z(r):
        return z_top - slope * (r - r_in)

    bm = bmesh.new()
    rows = []
    for i in range(segs):
        a = i / segs * TAU
        ro = rad(a)
        s, c = math.sin(a), math.cos(a)
        row = []
        for (r, dz) in ((r_in, 0.0), (ro, 0.0), (ro, -thick), (r_in, -thick)):
            row.append(bm.verts.new((center[0] + s * r, center[1] + c * r, z(r) + dz)))
        rows.append(row)
    for i in range(segs):
        a, b = rows[i], rows[(i + 1) % segs]
        for k in range(4):
            bm.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mk.obj_from_bm(bm, name, mat)


def coin(name, center, r, mats):
    """A gold cash coin (方孔钱) facing forward: gold disc, red face and a square hole."""
    gold, red = mats
    cx, cy, cz = center
    p = [mk.cylinder(name + "Rim", (cx, cy, cz), r, r, 0.035, gold, axis="Y", segments=28),
         mk.cylinder(name + "Face", (cx, cy + 0.012, cz), r * 0.74, r * 0.74, 0.02, red, axis="Y", segments=28),
         mk.box(name + "Hole", (cx, cy + 0.024, cz), (r * 0.42, 0.012, r * 0.42), gold)]
    for k in range(4):
        a = k / 4 * TAU + TAU / 8
        p.append(mk.sphere(name + "Stud%d" % k, (cx + math.cos(a) * r * 0.5, cy + 0.025, cz + math.sin(a) * r * 0.5),
                           r * 0.09, gold, subdiv=1))
    return p


# ---------- the Goat ----------
#
# Sculpted from signed distance fields (sdfkit): a cute, smiling goat's head (see the head
# section) and a body with shoulders, chest and belly under a robe with cloth folds. Fur and silk get
# their textures in Godot (scripts/rider_look.gd); the fur's markings are vertex colours.

def lin(hexcol):
    """Vertex colour for a hex colour. Slightly lighter than a strict sRGB-to-linear conversion,
    because the fur texture and the game's tonemapping darken and saturate fur a little."""
    c = np.array([int(hexcol[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)
    return c ** 1.6


def draped_collar(name, body_f, center, r_in, r_out, lobes, lobe_depth, mat, phase=0.0, lift=0.02,
                  thick=0.025, steep=1.1, segs=80, radial=6):
    """A cloud collar (云肩) draped over the shoulders: lobed outline, resting on the body."""
    def rad(a):
        c = max(0.0, math.cos(lobes * (a + phase)))
        return r_out - lobe_depth + lobe_depth * c ** 0.5
    angles = [i / segs * TAU for i in range(segs)]
    xy, rr = [], []
    for a in angles:
        ro = rad(a)
        for k in range(radial + 1):
            r = r_in + (ro - r_in) * k / radial
            xy.append((center[0] + math.sin(a) * r, center[1] + math.cos(a) * r))
            rr.append(r)
    h = sdf.top_heights(body_f, np.array(xy), 1.9, 0.6)
    Z = np.zeros(len(xy))
    for i in range(segs):
        prev = None
        for k in range(radial + 1):
            j = i * (radial + 1) + k
            z = h[j] + lift if not np.isnan(h[j]) else -1e9
            if prev is not None:
                dr = rr[j] - rr[j - 1]
                z = max(z, prev - steep * dr)
            Z[j] = z
            prev = z
    bm = bmesh.new()
    top = [[bm.verts.new((xy[i * (radial + 1) + k][0], xy[i * (radial + 1) + k][1], Z[i * (radial + 1) + k]))
            for k in range(radial + 1)] for i in range(segs)]
    bot = [[bm.verts.new((v.co.x, v.co.y, v.co.z - thick)) for v in row] for row in top]
    for i in range(segs):
        a, b = i, (i + 1) % segs
        for k in range(radial):
            bm.faces.new((top[a][k], top[b][k], top[b][k + 1], top[a][k + 1]))
            bm.faces.new((bot[a][k], bot[a][k + 1], bot[b][k + 1], bot[b][k]))
        bm.faces.new((top[a][radial], top[b][radial], bot[b][radial], bot[a][radial]))
        bm.faces.new((top[a][0], bot[a][0], bot[b][0], top[b][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mk.obj_from_bm(bm, name, mat)
    return smooth(o), [(xy[i * (radial + 1) + radial], Z[i * (radial + 1) + radial], angles[i]) for i in range(segs)]


def surface_ring(name, body_f, center, z, offset, tube_r, mat, segs=48, sides=8):
    pts = []
    for i in range(segs + 1):
        a = i / segs * TAU
        p = sdf.surface_along(body_f, (center[0], center[1], z), (math.sin(a), math.cos(a), 0.0))
        pts.append(Vector(p) + Vector((math.sin(a), math.cos(a), 0)) * offset)
    return smooth(mk.tube(name, pts, [tube_r] * len(pts), sides, mat, cap=False))


def rot_to(d, up=(0, 0, 1)):
    """3x3 matrix whose local +Y points along d (local Z stays as close to `up` as it can)."""
    y = Vector(d).normalized()
    x = y.cross(Vector(up)).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def goat():
    m = {
        "fur": mk.material("Fur", "f2ece0", 0.9),
        "eye": mk.material("Eye", "3a2418", 0.08),
        "pupil": mk.material("Pupil", "0c0806", 0.05),
        "shine": mk.material("Shine", "ffffff", 0.2),
        "nose": mk.material("Nose", "6e4248", 0.35),
        "tongue": mk.material("Tongue", "ef7d8c", 0.4),
        "brow": mk.material("Brow", "d9cdb8", 0.8),
        "hoof": mk.material("Hoof", "4a3c33", 0.45),
        "horn": mk.material("Horn", "b08a55", 0.5),
        "gold": mk.material("Gold", "e8b23a", 0.3, 0.85),
        "robe": mk.material("Silk", "c8102e", 0.42),
        "robe_dark": mk.material("SilkDark", "8c0c1e", 0.5),
        "jade": mk.material("Jade", "23735c", 0.25),
        "pearl": mk.material("Pearl", "fff6e6", 0.2),
        "cape": mk.material("Cape", "b50e28", 0.5, double_sided=True),
    }
    body, head = [], []

    # ================= head =================
    # Cute (chibi) proportions: a big round head with chubby cheeks, a short muzzle with an open
    # smile, big glossy eyes with sparkles, rosy cheeks, floppy ears, a fluffy forelock and small
    # curled horns.
    HC, HR = (0.0, -0.2, 1.93), (0.37, 0.34, 0.33)
    MC, MR = (0.0, 0.07, 1.8), (0.16, 0.13, 0.11)          # muzzle
    MOUTH_C, MOUTH_R, MOUTH_TOP = (0.0, 0.19, 1.776), (0.105, 0.07, 0.05), 1.776
    parts = [
        sdf.ellipsoid(HC, HR),
        sdf.ellipsoid(MC, MR),
        sdf.ellipsoid((0, -0.26, 1.62), (0.16, 0.15, 0.1)),               # short neck
        sdf.round_cone((0, 0.08, 1.71), (0, 0.1, 1.6), 0.045, 0.018),      # little beard
    ]
    for s in (-1, 1):
        parts.append(sdf.ellipsoid((s * 0.15, -0.07, 1.84), (0.18, 0.17, 0.15)))    # chubby cheeks
    # a fluffy forelock peeking out under the crown
    tuft = sdf.displace(sdf.union(sdf.sphere((0, 0.06, 2.2), 0.06), sdf.sphere((-0.06, 0.08, 2.17), 0.045),
                                  sdf.sphere((0.06, 0.08, 2.17), 0.045), k=0.03),
                        lambda P: 0.004 * sdf.value_noise(P, 30, 11))
    parts.append(tuft)
    f = parts[0]
    for g in parts[1:]:
        f = sdf.blend(f, g, 0.07)
    # the smile: an open D-shaped mouth, and a little groove from the nose down to it
    # a wide grin: the top edge curves up towards the corners
    mouth = lambda P: np.maximum(sdf.ellipsoid(MOUTH_C, MOUTH_R)(P), P[:, 2] - (MOUTH_TOP + 2.2 * P[:, 0] ** 2))
    f = sdf.cut(f, mouth, 0.012)
    f = sdf.cut(f, sdf.round_cone((0, 0.2, 1.835), (0, 0.205, 1.785), 0.006, 0.006), 0.006)
    ears = {}
    for s in (-1, 1):
        ec = (s * 0.4, -0.11, 1.88)
        rot = Matrix.Rotation(s * -0.4, 3, "Y") @ Matrix.Rotation(s * 0.25, 3, "Z") @ Matrix.Rotation(1.25, 3, "X")
        ear = sdf.cut(sdf.ellipsoid(ec, (0.16, 0.085, 0.04), rot),
                      sdf.ellipsoid(tuple(Vector(ec) + rot @ Vector((0.02, 0.0, 0.035))), (0.12, 0.055, 0.016), rot), 0.01)
        f = sdf.blend(f, ear, 0.04)
        ears[s] = (Vector(ec), rot)
    head_f = f

    eyes = {s: (Vector(surf(HC, HR, (s * 0.36, 0.85, 0.14))), Vector(surf(HC, HR, (s * 0.36, 0.85, 0.14))) - Vector(HC))
            for s in (-1, 1)}

    def fur_colors(P, N):
        C = np.tile(lin("f6f1e6"), (len(P), 1))
        # muzzle a touch creamier
        dm = np.linalg.norm((P - np.array(MC)) / np.array(MR), axis=1)
        w = np.clip(1.25 - dm, 0, 1)[:, None] * 0.6
        C = C * (1 - w) + lin("fff8ec") * w
        # inside the mouth: dark rosy red
        dmo = np.linalg.norm((P - np.array(MOUTH_C)) / (np.array(MOUTH_R) * 1.05), axis=1)
        w = ((dmo < 1.0) & (P[:, 2] < MOUTH_TOP + 2.2 * P[:, 0] ** 2 + 0.004)).astype(np.float32)[:, None]
        C = C * (1 - w) + lin("7a2630") * w
        # rosy cheeks
        for s in (-1, 1):
            c = np.array(surf(HC, HR, (s * 0.62, 0.72, -0.32)))
            d = np.linalg.norm(P - c, axis=1)
            w = np.clip(1 - d / 0.085, 0, 1)[:, None] ** 1.5 * 0.85
            C = C * (1 - w) + lin("f59aa6") * w
        # pink inside the ears
        for s in (-1, 1):
            ec, rot = ears[s]
            loc = (P - np.array(ec)) @ np.array(rot)
            nloc = N @ np.array(rot)
            inner = (np.linalg.norm(loc / np.array([0.13, 0.065, 1.0]), axis=1) < 1.0) & (loc[:, 2] > 0.004) & (nloc[:, 2] > 0.2)
            w = inner.astype(np.float32)[:, None] * 0.9
            C = C * (1 - w) + lin("f5aab0") * w
        C *= (1.0 + 0.025 * sdf.value_noise(P, 25, 7))[:, None]
        return C

    skull = sdf.to_mesh("Skull", head_f, (-0.62, -0.6, 1.45), (0.62, 0.32, 2.32), 0.004, m["fur"], target_tris=26000)
    sdf.paint(skull, fur_colors)
    head.append(skull)

    # nose and tongue
    head.append(ell("Nose", tuple(surf(MC, MR, (0, 0.8, 0.6)) + Vector((0, -0.006, 0))), (0.045, 0.026, 0.03), m["nose"]))
    head.append(ell("Tongue", (0, 0.16, 1.742), (0.055, 0.05, 0.02), m["tongue"]))

    # big glossy eyes with two sparkles
    for s in (-1, 1):
        c, n = eyes[s]
        R = rot_to(n)
        e = c - n.normalized() * 0.012
        head.append(ell("Eye%d" % s, tuple(e), (0.062, 0.03, 0.078), m["eye"], rot=R))
        head.append(ell("Pupil%d" % s, tuple(e + R @ Vector((0.0, 0.012, -0.006))), (0.04, 0.024, 0.05), m["pupil"], rot=R))
        head.append(ell("Shine%d" % s, tuple(e + R @ Vector((-s * 0.02, 0.027, 0.028))), (0.019, 0.008, 0.022), m["shine"], rot=R, subdiv=2))
        head.append(ell("Shine2%d" % s, tuple(e + R @ Vector((s * 0.022, 0.026, -0.03))), (0.009, 0.006, 0.009), m["shine"], rot=R, subdiv=2))


    # small curled ram horns: ridged spirals from the top of the head, coiling above the ears
    for s in (-1, 1):
        cen = Vector((0, -0.3, 2.1))
        base = Vector((0, -0.14, 2.22))
        r0 = (base - cen).length
        a0 = math.atan2(base.z - cen.z, base.y - cen.y)
        pts, rads = [], []
        n = 60
        for i in range(n):
            t = i / (n - 1)
            a = a0 + t * math.radians(330)
            r = r0 * (1 - 0.6 * t)
            x = s * (0.15 + 0.3 * (1 - (1 - min(1.0, t * 1.4)) ** 2))
            pts.append(Vector((x, cen.y + math.cos(a) * r, cen.z + math.sin(a) * r)))
            ridge = 1 + 0.06 * max(0.0, math.sin(t * 80)) ** 2
            rads.append((0.075 * (1 - t) + 0.028 * t) * ridge)
        head.append(smooth(mk.tube("Horn%d" % s, pts, rads, 16, m["horn"])))
        for i in (7, 18):
            tg = (pts[i + 1] - pts[i - 1]).normalized()
            head.append(smooth(mk.tube("HornRing%d_%d" % (s, i), [pts[i] - tg * 0.018, pts[i] + tg * 0.018],
                                       [rads[i] * 1.22] * 2, 16, m["gold"])))
        tip = pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.02
        head.append(mk.sphere("HornCap%d" % s, tuple(tip), 0.03, m["gold"], subdiv=2))
        head.append(smooth(mk.tube("Tassel%d" % s, [tip, tip + Vector((0, 0, -0.05)), tip + Vector((0, 0, -0.15))],
                                   [0.012, 0.028, 0.042], 10, m["robe"])))

    # a gold crown (金冠) with jewelled petals, a red pearl, and pearl strings (步摇)
    top = Vector(surf(HC, HR, (0, -0.05, 1)))
    cz = top.z - 0.04
    cy = top.y
    head.append(lathe("CrownBand", [(0.1, cz), (0.112, cz + 0.05), (0.125, cz + 0.1), (0.112, cz + 0.11)],
                      m["gold"], (0, cy), segs=36))
    for k in range(7):
        a = (k - 3) / 7 * math.pi * 1.3
        p = Vector((math.sin(a) * 0.118, cy + math.cos(a) * 0.118, cz + 0.16))
        rot = Matrix.Rotation(-a, 3, "Z")
        big = k % 2 == 1 or k == 3
        sz = (0.05, 0.014, 0.09) if big else (0.038, 0.013, 0.066)
        head.append(ell("Petal%d" % k, tuple(p), sz, m["gold"], rot=rot, subdiv=2))
        head.append(ell("Gem%d" % k, tuple(p + rot @ Vector((0, 0.014, 0.014))), (0.02, 0.009, 0.024),
                        m["robe"] if k != 3 else m["jade"], rot=rot, subdiv=2))
    head.append(mk.cylinder("CrownStem", (0, cy, cz + 0.18), 0.024, 0.016, 0.12, m["gold"], segments=12))
    head.append(ell("CrownPearl", (0, cy, cz + 0.29), (0.058, 0.058, 0.062), m["robe"]))
    head.append(ell("CrownTip", (0, cy, cz + 0.36), (0.02, 0.02, 0.024), m["gold"], subdiv=2))
    for s in (-1, 1):
        for j in range(4):
            head.append(mk.sphere("Bead%d_%d" % (s, j), (s * 0.13, cy - 0.01, cz + 0.03 - j * 0.045),
                                  0.016 if j < 3 else 0.025, m["pearl"] if j < 3 else m["robe"], subdiv=1))

    # ================= body =================
    BC = (0.0, -0.35)
    def folds(P):
        th = np.arctan2(P[:, 0] - BC[0], P[:, 1] - BC[1])
        w = np.clip((1.02 - P[:, 2]) / 0.3, 0, 1)
        return 0.011 * np.sin(15 * th + 2.5 * np.sin(9 * P[:, 2])) * w + 0.004 * sdf.value_noise(P, 18, 5)
    torso_parts = [
        sdf.ellipsoid((0, -0.35, 1.25), (0.29, 0.25, 0.27)),          # chest
        sdf.ellipsoid((0, -0.34, 0.93), (0.35, 0.31, 0.25)),          # belly
        sdf.round_cone((0, -0.35, 1.0), (0, -0.35, 0.69), 0.31, 0.43),  # skirt
    ]
    arms = {}
    for s in (-1, 1):
        sh, el, wr = (s * 0.27, -0.36, 1.39), (s * 0.4, -0.24, 1.13), (s * 0.33, 0.1, 1.04)
        torso_parts.append(sdf.ellipsoid((s * 0.22, -0.35, 1.38), (0.14, 0.13, 0.1)))   # shoulder
        torso_parts.append(sdf.chain([sh, el, wr], [0.1, 0.105, 0.13]))                    # sleeve
        arms[s] = (Vector(el), Vector(wr))
    f = torso_parts[0]
    for g in torso_parts[1:]:
        f = sdf.blend(f, g, 0.05)
    f = sdf.displace(f, folds)
    f = sdf.cut(f, lambda P: P[:, 2] - 0.62)                  # flat bottom on the seat
    for s in (-1, 1):                                          # open sleeve ends
        el, wr = arms[s]
        d = (wr - el).normalized()
        f = sdf.cut(f, sdf.sphere(tuple(wr + d * 0.1), 0.115), 0.01)
    robe_f = f
    robe = sdf.to_mesh("Robe", robe_f, (-0.62, -0.8, 0.6), (0.62, 0.35, 1.62), 0.006, m["robe"], target_tris=18000)
    body.append(robe)

    # forelegs: fur wrists coming out of the sleeves, ending in cloven hooves
    for s in (-1, 1):
        el, wr = arms[s]
        d = (wr - el).normalized()
        a = wr - d * 0.02
        b = wr + d * 0.1
        leg = sdf.round_cone(tuple(a), tuple(b), 0.05, 0.042)
        o = sdf.to_mesh("Leg%d" % s, leg, tuple(np.minimum(a, b) - 0.08), tuple(np.maximum(a, b) + 0.08), 0.004, m["fur"], target_tris=1200)
        sdf.paint(o, lambda P, N: np.tile(lin("ebe3d4"), (len(P), 1)))
        body.append(o)
        side = Vector((1, 0, 0)).cross(d).normalized()
        for t in (-1, 1):   # two toes
            c = b + d * 0.045 + Vector((t * 0.022, 0, 0)) - side * 0.005
            body.append(ell("Toe%d_%d" % (s, t), tuple(c), (0.022, 0.045, 0.035), m["hoof"], rot=rot_to(d)))

    # gold-edged hem with wave-pattern scallops (海水江崖), jade-and-gold belt, coin medallion
    body.append(surface_ring("HemGold", robe_f, BC, 0.635, 0.0, 0.018, m["gold"], segs=64))
    body.append(surface_ring("HemGold2", robe_f, BC, 0.74, -0.002, 0.012, m["gold"], segs=64))
    for k in range(24):
        a = k / 24 * TAU
        p = sdf.surface_along(robe_f, (BC[0], BC[1], 0.69), (math.sin(a), math.cos(a), 0))
        body.append(ell("Wave%d" % k, tuple(p), (0.03, 0.03, 0.022), m["gold"], subdiv=2))
    body.append(surface_ring("Belt", robe_f, BC, 0.95, -0.01, 0.034, m["robe_dark"], segs=64, sides=10))
    for k in range(9):
        a = (k - 4) / 9 * math.pi * 1.1
        p = Vector(sdf.surface_along(robe_f, (BC[0], BC[1], 0.95), (math.sin(a), math.cos(a), 0))) \
            + Vector((math.sin(a), math.cos(a), 0)) * 0.025
        body.append(mk.box("Plaque%d" % k, tuple(p), (0.07, 0.02, 0.06), m["gold" if k % 2 else "jade"],
                           rot=Matrix.Rotation(-a, 3, "Z"), bevel=0.006))
    cp = Vector(sdf.surface_along(robe_f, (0, -0.35, 1.18), (0, 1, 0)))
    body += coin("Coin", (0.0, cp.y + 0.012, 1.18), 0.11, (m["gold"], m["robe_dark"]))
    for z in (0.82, 0.87):
        p = Vector(sdf.surface_along(robe_f, (0, -0.35, z), (0, 1, 0)))
        body.append(mk.sphere("Frog%.2f" % z, tuple(p), 0.024, m["gold"], subdiv=2))

    # cloud collar in three layers (gold, jade, red), draped over the shoulders, pearl drops
    col, rim = draped_collar("CollarGold", robe_f, BC, 0.17, 0.52, 8, 0.1, m["gold"], lift=0.018)
    body.append(col)
    body.append(draped_collar("CollarJade", robe_f, BC, 0.17, 0.42, 8, 0.08, m["jade"], phase=TAU / 16, lift=0.034)[0])
    body.append(draped_collar("CollarRed", robe_f, BC, 0.17, 0.31, 8, 0.05, m["robe"], lift=0.05)[0])
    for k in range(8):
        (x, y), z, a = rim[k * len(rim) // 8]
        body.append(mk.sphere("Drop%d" % k, (x, y, z - 0.045), 0.024, m["pearl"], subdiv=2))
    body.append(lathe("Collar", [(0.17, 1.5), (0.178, 1.6), (0.165, 1.63)], m["gold"], (0, -0.32)))

    # cape, flowing back over the kart, with a gold hem
    def billow(u, v):
        return Vector((0, -0.14 * math.sin(math.pi * u) * v - 0.03 * math.sin(u * TAU * 2) * v, 0))
    cape = mk.quad_panel("Cape", [(-0.26, -0.58, 1.5), (0.26, -0.58, 1.5), (0.5, -0.98, 0.95), (-0.5, -0.98, 0.95)],
                         m["cape"], subdiv=16, wave=billow)
    body.append(smooth(cape))
    hem = [Vector((-0.5 + 1.0 * u, -0.98, 0.95)) + billow(u, 1.0) for u in (i / 24 for i in range(25))]
    body.append(smooth(mk.tube("CapeHem", hem, [0.02] * len(hem), 8, m["gold"])))

    for o in body + head:   # parts without fur markings get white vertex colours (no tint)
        if "Col" not in o.data.color_attributes:
            sdf.paint(o, lambda P, N: np.ones((len(P), 3), dtype=np.float32))
    torso = mk.join(body, "Torso")
    skull = mk.join(head, "Skull")
    root = mk.empty("GoatRider")
    mk.parent(torso, root)
    mk.parent(skull, root)
    return root


# ---------- the other eleven animals ----------
#
# One builder for every other animal, in the Goat's cute, smiling chibi style, from a spec in
# ANIMALS below. Each wears a simpler New Year outfit than the Goat: a red (or gold) satin
# jacket with gold trim, a gold placket and frog buttons, and usually a little red cap.

HC = (0.0, -0.2, 1.93)                  # head centre (same as the Goat)


def tube_fur(name, pts, radii, mat, color_fn, sides=12):
    o = smooth(mk.tube(name, pts, radii, sides, mat))
    return sdf.paint(o, color_fn)


def solid(hexcol):
    c = lin(hexcol)
    return lambda P, N: np.tile(c, (len(P), 1))


def ear_rot(s, lean, yaw=0.0, pitch=0.0):
    """Ear frame: local x = width, local y = up (the long axis), local -z = forward (the open side)."""
    return (Matrix.Rotation(s * lean, 3, "Y") @ Matrix.Rotation(s * yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X")
            @ Matrix.Rotation(math.pi / 2, 3, "X"))


ANIMALS = {
    "rat": dict(fur="a7a9b8", muzzle_col="ece6ee", nose="f07f98", inner="f5a7b6", head=(0.36, 0.33, 0.32),
                muzzle=((0, 0.1, 1.79), (0.13, 0.15, 0.1)), ears=dict(dir=(0.62, -0.15, 0.75), size=(0.17, 0.16, 0.035), lean=0.55),
                teeth=True, whiskers="5c5a66", tail="rat", hands="paw", hand_col="f2b6c2"),
    "ox": dict(fur="94603a", muzzle_col="e9c9a8", nose="8a5a4e", inner="e8a68e", head=(0.38, 0.34, 0.33),
               muzzle=((0, 0.08, 1.79), (0.2, 0.15, 0.13)), ears=dict(dir=(0.95, -0.2, 0.15), size=(0.07, 0.15, 0.035), lean=1.55, out=0.06),
               horns="ox", nose_ring=True, nostrils=True, tuft="4a2c18", tail="ox", hands="hoof", hat=0.8),
    "tiger": dict(fur="f08a24", muzzle_col="fffaf2", nose="f07f98", inner="fffaf2", head=(0.38, 0.34, 0.33),
                  muzzle=((0, 0.08, 1.8), (0.15, 0.12, 0.1)), pads=True, ears=dict(dir=(0.6, -0.15, 0.78), size=(0.11, 0.1, 0.035), lean=0.5),
                  stripes=True, whiskers="fffaf2", tail="tiger", hands="paw", hand_col="fffaf2", jacket="1d1d1d"),
    "rabbit": dict(fur="f6ecea", muzzle_col="ffffff", nose="f07f98", inner="f6a8b8", head=(0.36, 0.33, 0.32),
                   muzzle=((0, 0.08, 1.8), (0.13, 0.11, 0.09)), pads=True,
                   ears=dict(dir=(0.32, -0.15, 0.94), size=(0.085, 0.32, 0.04), lean=0.18),
                   teeth=True, whiskers="d9cfd0", tail="rabbit", hands="paw", hat=0.62),
    "dragon": dict(fur="d8352a", muzzle_col="f6c64e", nose="b8281f", inner="f6c64e", head=(0.38, 0.35, 0.33),
                   muzzle=((0, 0.1, 1.8), (0.18, 0.17, 0.12)), nostrils=True,
                   ears=dict(dir=(0.8, -0.3, 0.45), size=(0.06, 0.16, 0.025), lean=1.0, yaw=0.3),
                   antlers=True, barbels=True, mane=True, brows="f6c64e", tail="dragon", hands="claw", hand_col="f6c64e",
                   belly="f6c64e", jacket="e8a51c", hat=None),
    "snake": dict(fur="5aa844", muzzle_col="e7efb0", nose="3e7a30", inner="e7efb0", head=(0.4, 0.36, 0.3),
                  muzzle=((0, 0.1, 1.78), (0.22, 0.13, 0.09)), ears=None, spots="3f8a32", fork=True,
                  belly="e7efb0", tail="snake", arms=False),
    "horse": dict(fur="a0612e", muzzle_col="e8c09a", nose="6e4636", inner="d9a07a", head=(0.36, 0.34, 0.33),
                  muzzle=((0, 0.12, 1.78), (0.15, 0.19, 0.12)), nostrils=True,
                  ears=dict(dir=(0.42, -0.2, 0.88), size=(0.07, 0.17, 0.035), lean=0.3),
                  mane="3e2416", tail="horse", hands="hoof", hat=None),
    "monkey": dict(fur="8f5a34", muzzle_col="f2c8a0", nose="7a4a3a", inner="f2c8a0", head=(0.36, 0.33, 0.32),
                   muzzle=((0, 0.09, 1.79), (0.15, 0.11, 0.1)), face="f2c8a0",
                   ears=dict(dir=(1.0, -0.05, 0.05), size=(0.12, 0.13, 0.035), lean=1.2, out=0.03),
                   tuft="8f5a34", tail="monkey", hands="paw", hand_col="f2c8a0"),
    "rooster": dict(fur="f6c845", muzzle_col="f6c845", nose=None, inner="f6c845", head=(0.36, 0.34, 0.34),
                    muzzle=((0, 0.06, 1.82), (0.1, 0.08, 0.08)), ears=None, beak=True, comb=True, mouth=False,
                    tail="rooster", hands="wing", hat=None),
    "dog": dict(fur="d29a55", muzzle_col="f6e2c2", nose="241a16", inner="8c5430", head=(0.37, 0.34, 0.33),
                muzzle=((0, 0.1, 1.79), (0.16, 0.15, 0.11)), nose_size=1.5,
                ears=dict(dir=(0.78, -0.15, 0.5), size=(0.1, 0.2, 0.035), lean=2.7, out=0.04, color="8c5430"),
                spots="f6e2c2", tongue_out=True, tail="dog", hands="paw", hand_col="f6e2c2"),
    "pig": dict(fur="f5a9b6", muzzle_col="f5a9b6", nose=None, inner="ec8898", head=(0.38, 0.35, 0.33),
                muzzle=((0, 0.06, 1.79), (0.14, 0.12, 0.1)),
                ears=dict(dir=(0.6, -0.1, 0.75), size=(0.11, 0.13, 0.03), lean=0.6, pitch=-0.9),
                snout=True, tail="pig", hands="hoof", hoof_col="d9798a"),
}


def cute_animal(rid):
    sp = ANIMALS[rid]
    HR = sp["head"]
    MC, MR = sp["muzzle"]
    m = {
        "fur": mk.material("Fur", "ffffff", 0.9),
        "eye": mk.material("Eye", "3a2418", 0.08),
        "pupil": mk.material("Pupil", "0c0806", 0.05),
        "shine": mk.material("Shine", "ffffff", 0.2),
        "nose": mk.material("Nose", sp.get("nose") or "6e4248", 0.35),
        "tongue": mk.material("Tongue", "ef7d8c", 0.4),
        "tooth": mk.material("Tooth", "fffdf6", 0.3),
        "whisker": mk.material("Whisker", sp.get("whiskers") or "555555", 0.6),
        "gold": mk.material("Gold", "e8b23a", 0.3, 0.85),
        "satin": mk.material("Satin", sp.get("jacket", "c8102e"), 0.4),
        "hat": mk.material("Hat", "c8102e", 0.4),
        "pearl": mk.material("Pearl", "fff6e6", 0.2),
        "horn": mk.material("Horn", "efe2c2", 0.45),
        "hoof": mk.material("Hoof", sp.get("hoof_col", "4a3c33"), 0.45),
        "red": mk.material("Comb", "e0262c", 0.45),
        "beak": mk.material("Beak", "f39a28", 0.4),
        "mane": mk.material("Mane", "f39a28", 0.5),
        "claw": mk.material("Claw", "fff3d6", 0.3),
    }
    head, body = [], []
    has_mouth = sp.get("mouth", True)
    k = MR[0] / 0.16
    MOUTH_C = (0.0, MC[1] + MR[1] - 0.012, MC[2] - 0.026)
    MOUTH_R = (0.105 * k, 0.07, 0.05 * min(1.0, k + 0.2))
    MOUTH_TOP = MOUTH_C[2]

    # ---------- head shape ----------
    parts = [sdf.ellipsoid(HC, HR), sdf.ellipsoid(MC, MR),
             sdf.ellipsoid((0, -0.26, 1.62), (0.16, 0.15, 0.1))]          # short neck
    for s in (-1, 1):
        parts.append(sdf.ellipsoid((s * 0.15, -0.07, 1.84), (0.18, 0.17, 0.15)))   # chubby cheeks
        if sp.get("pads"):     # cat/rabbit whisker pads
            parts.append(sdf.ellipsoid((s * 0.055, MC[1] + MR[1] * 0.55, MC[2] + 0.012), (0.07, 0.06, 0.055)))
    if sp.get("tuft"):         # a little tuft of hair on top
        t = sp["tuft"]
        parts.append(sdf.displace(sdf.union(*[sdf.round_cone((x * 0.05, -0.12 + abs(x) * 0.02, 2.2), (x * 0.09, -0.1, 2.33 - abs(x) * 0.04), 0.045, 0.012)
                                              for x in (-1, 0, 1)], k=0.02), lambda P: 0.004 * sdf.value_noise(P, 40, 3)))
    mane_pts = []
    if isinstance(sp.get("mane"), str):   # horse: a tufted mane from forehead to neck
        for i in range(9):
            a = math.radians(70 + i * 16)
            p = Vector(surf(HC, HR, (0, math.cos(a), math.sin(a)))) + Vector((0, 0, 0)) * 0
            mane_pts.append(p)
            parts.append(sdf.displace(sdf.sphere(tuple(p), 0.07 - 0.002 * i), lambda P: 0.008 * sdf.value_noise(P, 35, i)))
        mane_pts.append(Vector((0, -0.48, 1.68)))
        parts.append(sdf.sphere((0, -0.47, 1.7), 0.07))
    f = parts[0]
    for g in parts[1:]:
        f = sdf.blend(f, g, 0.07)
    if has_mouth:
        mouth = lambda P: np.maximum(sdf.ellipsoid(MOUTH_C, MOUTH_R)(P), P[:, 2] - (MOUTH_TOP + 2.2 * P[:, 0] ** 2))
        f = sdf.cut(f, mouth, 0.012)
    if sp.get("nostrils"):
        for s in (-1, 1):
            f = sdf.cut(f, sdf.ellipsoid((s * MR[0] * 0.38, MC[1] + MR[1] * 0.93, MC[2] + MR[2] * 0.35), (0.018, 0.02, 0.012)), 0.008)
    ears = {}
    if sp.get("ears"):
        e = sp["ears"]
        w, h, t = e["size"]
        for s in (-1, 1):
            d = Vector((s * e["dir"][0], e["dir"][1], e["dir"][2]))
            base = Vector(surf(HC, HR, tuple(d)))
            rot = ear_rot(s, e["lean"], e.get("yaw", 0.0), e.get("pitch", 0.0))
            up = rot @ Vector((0, 1, 0))
            ec = base + up * (h * 0.75) + Vector((s, 0, 0)) * e.get("out", 0.0)
            ear = sdf.cut(sdf.ellipsoid(tuple(ec), (w, h, t), rot),
                          sdf.ellipsoid(tuple(ec + rot @ Vector((0, 0.0, -t * 0.9))), (w * 0.72, h * 0.75, t * 0.45), rot), 0.01)
            f = sdf.blend(f, ear, 0.04)
            ears[s] = (ec, rot, w, h)
    head_f = f

    eyes = {s: Vector(surf(HC, HR, (s * 0.36, 0.85, 0.14))) for s in (-1, 1)}

    fur, muz = lin(sp["fur"]), lin(sp["muzzle_col"])

    def colors(P, N):
        C = np.tile(fur, (len(P), 1))
        dm = np.linalg.norm((P - np.array(MC)) / np.array(MR), axis=1)
        w = np.clip(1.3 - dm, 0, 1)[:, None] ** 0.7
        C = C * (1 - w) + muz * w
        if sp.get("belly"):    # chin and throat
            w = np.clip((1.8 - P[:, 2]) / 0.08, 0, 1) * (P[:, 1] > -0.12) * (np.abs(P[:, 0]) < 0.22)
            C = C * (1 - w[:, None]) + lin(sp["belly"]) * w[:, None]
        if sp.get("face"):     # monkey: a heart-shaped bare face
            fc = lin(sp["face"])
            w = np.zeros(len(P), np.float32)
            for s in (-1, 1):
                de = np.linalg.norm((P - np.array(eyes[s])) * np.array([1, 0.6, 1]), axis=1)
                w = np.maximum(w, np.clip((0.15 - de) / 0.015, 0, 1))
            w *= (P[:, 1] > HC[1] + 0.12)
            C = C * (1 - w[:, None]) + fc * w[:, None]
        if sp.get("stripes"):  # tiger: 王 on the forehead, stripes on the cheeks and back of the head
            ink = lin("2a1d14")
            x, y, z = P[:, 0], P[:, 1], P[:, 2]
            front = (y > HC[1] + 0.12) & (np.abs(x) < 0.1)
            bars = (np.abs(z - 2.15) < 0.009) | (np.abs(z - 2.185) < 0.009) | (np.abs(z - 2.22) < 0.009)
            wang = front & ((bars & (np.abs(x) < 0.075 - (np.abs(z - 2.185) < 0.01) * 0.02)) | ((np.abs(x) < 0.011) & (z > 2.14) & (z < 2.23)))
            phi = np.arctan2(x, y - HC[1])
            side = (np.abs(phi) > 0.9) & (z > 1.72)
            band = np.sin(np.abs(phi) * 11 + z * 6) > 0.72
            stripe = side & band & (dm > 1.25)
            w = (wang | stripe).astype(np.float32)
            C = C * (1 - w[:, None]) + ink * w[:, None]
            w = (np.abs(x) > 0.05) & (y > HC[1] + 0.2) & (z > 1.95) & (z < 2.03) & (np.abs(np.abs(x) - 0.13) < 0.07)
            C[w] = C[w] * 0.3 + muz * 0.7      # pale patches over the eyes
        if sp.get("spots"):    # snake scales pattern / dog eye patch
            if rid == "snake":
                n = sdf.value_noise(P, 14, 9)
                w = ((n > 0.45) & (P[:, 2] > 1.86) & (dm > 1.2)).astype(np.float32)
            else:
                d = np.linalg.norm(P - np.array(eyes[1]) - np.array([0.02, -0.01, 0.06]), axis=1)
                w = np.clip((0.07 - d) / 0.012, 0, 1)
            C = C * (1 - w[:, None]) + lin(sp["spots"]) * w[:, None]
        if mane_pts:
            d = np.min(np.stack([np.linalg.norm(P - np.array(p), axis=1) for p in mane_pts]), axis=0)
            w = np.clip((0.085 - d) / 0.02, 0, 1)
            C = C * (1 - w[:, None]) + lin(sp["mane"]) * w[:, None]
        if sp.get("tuft") and rid == "ox":
            w = np.clip((P[:, 2] - 2.18) / 0.03, 0, 1) * (P[:, 1] > -0.25)
            C = C * (1 - w[:, None]) + lin(sp["tuft"]) * w[:, None]
        if has_mouth:
            dmo = np.linalg.norm((P - np.array(MOUTH_C)) / (np.array(MOUTH_R) * 1.05), axis=1)
            w = ((dmo < 1.0) & (P[:, 2] < MOUTH_TOP + 2.2 * P[:, 0] ** 2 + 0.004)).astype(np.float32)
            C = C * (1 - w[:, None]) + lin("7a2630") * w[:, None]
        for s in (-1, 1):      # rosy cheeks
            c = np.array(surf(HC, HR, (s * 0.62, 0.72, -0.32)))
            d = np.linalg.norm(P - c, axis=1)
            w = np.clip(1 - d / 0.08, 0, 1)[:, None] ** 1.5 * 0.7
            C = C * (1 - w) + lin("f58a9a") * w
        for s, (ec, rot, w_, h_) in ears.items():
            loc = (P - np.array(ec)) @ np.array(rot)
            nloc = N @ np.array(rot)
            on_ear = np.linalg.norm(loc / np.array([w_ * 1.05, h_ * 1.05, 0.08]), axis=1) < 1.0
            if sp["ears"].get("color"):
                C[on_ear] = lin(sp["ears"]["color"])
            inner = on_ear & (np.linalg.norm(loc / np.array([w_ * 0.75, h_ * 0.78, 1.0]), axis=1) < 1.0) & (loc[:, 2] < 0.0) & (nloc[:, 2] < -0.2)
            wi = inner.astype(np.float32)[:, None] * 0.9
            C = C * (1 - wi) + lin(sp["inner"]) * wi
            if rid == "tiger":   # black backs on tiger ears
                back = on_ear & (nloc[:, 2] > 0.3)
                C[back] = lin("2a1d14")
        C *= (1.0 + 0.025 * sdf.value_noise(P, 25, 7))[:, None]
        return C

    top_z = 2.75 if rid == "rabbit" else 2.45
    skull = sdf.to_mesh("Skull", head_f, (-0.75, -0.62, 1.45), (0.75, 0.45, top_z), 0.0045, m["fur"], target_tris=20000)
    sdf.paint(skull, colors)
    head.append(skull)

    # ---------- face ----------
    if sp.get("nose"):
        ns = sp.get("nose_size", 1.0)
        head.append(ell("Nose", tuple(surf(MC, MR, (0, 0.8, 0.6)) + Vector((0, -0.006, 0))), (0.045 * ns, 0.026 * ns, 0.03 * ns), m["nose"]))
    if has_mouth:
        if sp.get("tongue_out"):
            head.append(ell("Tongue", (0, MOUTH_C[1] + 0.01, MOUTH_C[2] - 0.05), (0.05, 0.035, 0.06), m["tongue"],
                            rot=Matrix.Rotation(-0.5, 3, "X")))
        else:
            head.append(ell("Tongue", (0, MOUTH_C[1] - 0.03, MOUTH_C[2] - 0.034), (0.055 * k, 0.05, 0.02), m["tongue"]))
        if sp.get("teeth"):
            for s in (-1, 1):
                head.append(mk.box("Tooth%d" % s, (s * 0.014, MOUTH_C[1] + 0.006, MOUTH_TOP - 0.014), (0.024, 0.012, 0.03), m["tooth"], bevel=0.004))
    if sp.get("fork"):   # snake: a little forked tongue poking out of the smile
        b = Vector((0, MOUTH_C[1] + 0.01, MOUTH_C[2] - 0.025))
        for s in (-1, 1):
            head.append(smooth(mk.tube("Fork%d" % s, [b, b + Vector((0, 0.07, -0.01)), b + Vector((s * 0.03, 0.12, -0.02))],
                                       [0.012, 0.01, 0.003], 8, m["tongue"])))
    for s in (-1, 1):
        c = eyes[s]
        n = c - Vector(HC)
        R = rot_to(n)
        e = c - n.normalized() * 0.012
        head.append(ell("Eye%d" % s, tuple(e), (0.062, 0.03, 0.078), m["eye"], rot=R))
        head.append(ell("Pupil%d" % s, tuple(e + R @ Vector((0.0, 0.012, -0.006))), (0.04, 0.024, 0.05), m["pupil"], rot=R))
        head.append(ell("Shine%d" % s, tuple(e + R @ Vector((-s * 0.02, 0.027, 0.028))), (0.019, 0.008, 0.022), m["shine"], rot=R, subdiv=2))
        head.append(ell("Shine2%d" % s, tuple(e + R @ Vector((s * 0.022, 0.026, -0.03))), (0.009, 0.006, 0.009), m["shine"], rot=R, subdiv=2))
        if sp.get("brows"):
            head.append(ell("Brow%d" % s, tuple(Vector(surf(HC, HR, (s * 0.38, 0.75, 0.5)))), (0.06, 0.025, 0.022), m["mane"],
                            rot=Matrix.Rotation(s * 0.5, 3, "Z") @ Matrix.Rotation(s * 0.25, 3, "Y"), subdiv=2))
        if sp.get("whiskers"):
            for j, ang in enumerate((-0.25, 0.0, 0.25)):
                o = Vector((s * MR[0] * 0.8, MC[1] + MR[1] * 0.45, MC[2] + 0.01))
                tip = o + Vector((s * 0.22, -0.05, 0.08 * ang * 2.5 + ang * 0.1))
                mid = (o + tip) / 2 + Vector((0, 0, 0.015))
                head.append(smooth(mk.tube("Whisker%d_%d" % (s, j), [o, mid, tip], [0.004, 0.003, 0.0015], 6, m["whisker"])))
    if sp.get("snout"):    # pig: a round snout disc with two nostrils
        c = Vector(surf(MC, MR, (0, 1, 0.1)))
        head.append(sdf.paint(mk.cylinder("Snout", tuple(c + Vector((0, 0.01, 0))), 0.085, 0.08, 0.07, m["fur"], axis="Y", segments=28),
                              solid("f28da0")))
        for s in (-1, 1):
            head.append(ell("Nostril%d" % s, tuple(c + Vector((s * 0.03, 0.046, 0.0))), (0.014, 0.006, 0.024), m["pupil"], subdiv=2))
    if sp.get("beak"):     # rooster: an open beak with a tongue, a comb and a wattle
        b = Vector(surf(MC, MR, (0, 1, 0.1)))
        head.append(smooth(mk.tube("BeakTop", [b + Vector((0, -0.04, 0.035)), b + Vector((0, 0.06, 0.02)), b + Vector((0, 0.13, -0.015))],
                                   [0.075, 0.05, 0.008], 14, m["beak"])))
        head.append(smooth(mk.tube("BeakLow", [b + Vector((0, -0.04, -0.035)), b + Vector((0, 0.05, -0.055)), b + Vector((0, 0.09, -0.06))],
                                   [0.055, 0.035, 0.008], 14, m["beak"])))
        head.append(ell("Tongue", tuple(b + Vector((0, 0.04, -0.035))), (0.03, 0.04, 0.012), m["tongue"]))
        for j, (y, z, r) in enumerate(((0.04, 2.3, 0.08), (-0.08, 2.35, 0.095), (-0.2, 2.32, 0.085), (-0.3, 2.24, 0.07))):
            head.append(ell("Comb%d" % j, (0, y, z), (0.04, r * 0.9, r), m["red"]))
        for s in (-1, 1):
            head.append(ell("Wattle%d" % s, tuple(b + Vector((s * 0.02, 0.02, -0.12))), (0.03, 0.025, 0.05), m["red"]))

    # ---------- horns, antlers, mane ----------
    if sp.get("horns") == "ox":
        for s in (-1, 1):
            b = Vector(surf(HC, HR, (s * 0.65, -0.15, 0.75)))
            pts = mk.bez(b - Vector((s * 0.03, 0, 0.02)), b + Vector((s * 0.22, 0, 0.0)), b + Vector((s * 0.26, 0.04, 0.2)), 14)
            head.append(smooth(mk.tube("Horn%d" % s, pts, [0.07 - 0.055 * (i / 13) for i in range(14)], 14, m["horn"])))
            head.append(smooth(mk.tube("HornRing%d" % s, [pts[3], pts[4]], [0.068, 0.068], 14, m["gold"])))
    if sp.get("nose_ring"):
        c = Vector(surf(MC, MR, (0, 1, -0.2)))
        pts = [c + Vector((math.sin(a) * 0.045, 0.012, -0.03 - math.cos(a) * 0.045)) for a in (i / 24 * TAU for i in range(25))]
        head.append(smooth(mk.tube("NoseRing", pts, [0.009] * 25, 8, m["gold"], cap=False)))
    if sp.get("antlers"):
        for s in (-1, 1):
            b = Vector(surf(HC, HR, (s * 0.35, -0.2, 0.92)))
            main = mk.bez(b, b + Vector((s * 0.08, -0.05, 0.16)), b + Vector((s * 0.2, -0.12, 0.26)), 10)
            head.append(smooth(mk.tube("Antler%d" % s, main, [0.035 - 0.02 * (i / 9) for i in range(10)], 10, m["gold"])))
            for j, i in enumerate((4, 7)):
                p = main[i]
                head.append(smooth(mk.tube("Tine%d_%d" % (s, j), [p, p + Vector((s * 0.02, 0.04, 0.09))], [0.022, 0.01], 8, m["gold"])))
    if sp.get("barbels"):
        for s in (-1, 1):
            o = Vector((s * MR[0] * 0.7, MC[1] + MR[1] * 0.8, MC[2] + 0.04))
            pts = mk.bez(o, o + Vector((s * 0.2, 0.05, 0.02)), o + Vector((s * 0.33, -0.12, -0.12)), 12)
            head.append(smooth(mk.tube("Barbel%d" % s, pts, [0.016 - 0.012 * (i / 11) for i in range(12)], 8, m["mane"])))
    if sp.get("mane") is True:      # dragon: flame-like mane spikes down the back of the head
        for i in range(7):
            a = math.radians(95 + i * 18)
            p = Vector(surf(HC, HR, (0, math.cos(a), math.sin(a))))
            out = (p - Vector(HC)).normalized()
            head.append(ell("Spike%d" % i, tuple(p + out * 0.05), (0.03, 0.09, 0.08), m["mane"], rot=rot_to(out.cross(Vector((1, 0, 0))))))

    # ---------- the little red cap ----------
    hat = sp.get("hat", 1.0)
    if hat:
        top = Vector(surf(HC, HR, (0, -0.15, 1)))
        r = 0.2 * hat
        cz = top.z - 0.07 * hat
        prof = [(r * math.cos(a), cz + r * 0.85 * math.sin(a)) for a in (i / 12 * math.pi / 2 for i in range(13))]
        head.append(lathe("Cap", prof, m["hat"], (0, top.y), segs=40))
        head.append(ring("CapBand", (0, top.y), r * 1.01, cz + 0.012, 0.022 * hat, m["gold"], segs=40))
        head.append(ell("CapKnob", (0, top.y, cz + r * 0.85 + 0.02), (0.035 * hat, 0.035 * hat, 0.03 * hat), m["gold"], subdiv=2))
        head.append(smooth(mk.tube("CapTassel", [Vector((0, top.y - 0.01, cz + r * 0.85 + 0.02)), Vector((0, top.y - r * 0.9, cz + r * 0.4)),
                                                 Vector((0, top.y - r * 1.1, cz + 0.05))], [0.012, 0.018, 0.035], 8, m["hat"])))

    # ---------- body: a satin jacket with gold trim ----------
    BC = (0.0, -0.35)
    arms = sp.get("arms", True)
    tparts = [sdf.ellipsoid((0, -0.35, 1.24), (0.28, 0.25, 0.27)), sdf.ellipsoid((0, -0.34, 0.93), (0.34, 0.31, 0.25)),
              sdf.round_cone((0, -0.35, 1.0), (0, -0.35, 0.69), 0.3, 0.38)]
    hands = {}
    for s in (-1, 1):
        tparts.append(sdf.ellipsoid((s * 0.21, -0.35, 1.37), (0.13, 0.12, 0.1)))
        if arms:
            sh, el, wr = (s * 0.27, -0.36, 1.37), (s * 0.38, -0.24, 1.12), (s * 0.31, 0.08, 1.03)
            tparts.append(sdf.chain([sh, el, wr], [0.095, 0.1, 0.115]))
            hands[s] = (Vector(el), Vector(wr))
    f = tparts[0]
    for g in tparts[1:]:
        f = sdf.blend(f, g, 0.05)
    f = sdf.displace(f, lambda P: 0.006 * np.sin(13 * np.arctan2(P[:, 0], P[:, 1] + 0.35) + 2 * np.sin(8 * P[:, 2]))
                     * np.clip((1.0 - P[:, 2]) / 0.3, 0, 1) + 0.003 * sdf.value_noise(P, 18, 5))
    f = sdf.cut(f, lambda P: P[:, 2] - 0.62)
    for s, (el, wr) in hands.items():
        d = (wr - el).normalized()
        f = sdf.cut(f, sdf.sphere(tuple(wr + d * 0.09), 0.1), 0.01)
    jacket_f = f
    body.append(sdf.to_mesh("Jacket", jacket_f, (-0.6, -0.78, 0.6), (0.6, 0.3, 1.62), 0.0065, m["satin"], target_tris=11000))

    # trims: hem, mandarin collar, placket with frog buttons, cuffs
    body.append(surface_ring("Hem", jacket_f, BC, 0.66, 0.0, 0.017, m["gold"], segs=56))
    body.append(lathe("Collar", [(0.165, 1.5), (0.172, 1.6), (0.16, 1.625)], m["satin"], (0, -0.32)))
    body.append(ring("CollarTrim", (0, -0.32), 0.172, 1.615, 0.012, m["gold"], segs=40))
    zs = np.linspace(1.48, 0.68, 14)
    placket = [Vector(sdf.surface_along(jacket_f, (0, -0.35, float(z)), (0, 1, 0))) + Vector((0, 0.004, 0)) for z in zs]
    body.append(smooth(mk.tube("Placket", placket, [0.014] * len(placket), 8, m["gold"])))
    for j, z in enumerate((1.36, 1.2, 1.04)):
        p = Vector(sdf.surface_along(jacket_f, (0, -0.35, z), (0, 1, 0)))
        body.append(ell("Frog%d" % j, tuple(p + Vector((0, 0.01, 0))), (0.06, 0.016, 0.018), m["gold"], subdiv=2))
        body.append(mk.sphere("Knot%d" % j, tuple(p + Vector((0, 0.022, 0))), 0.02, m["gold"], subdiv=2))
    hand_col = sp.get("hand_col", sp["fur"])
    for s, (el, wr) in hands.items():
        d = (wr - el).normalized()
        cuff = [wr - d * 0.015, wr + d * 0.012]
        body.append(smooth(mk.tube("Cuff%d" % s, cuff, [0.12, 0.122], 16, m["gold"])))
        kind = sp.get("hands", "paw")
        if kind == "wing":
            for j in range(4):
                a = (j - 1.5) * 0.3
                fd = (Matrix.Rotation(s * a, 3, "Z") @ d).normalized()
                body.append(sdf.paint(ell("Feather%d_%d" % (s, j), tuple(wr + fd * 0.1), (0.035, 0.1, 0.018), m["fur"], rot=rot_to(fd)),
                                      solid(sp["fur"])))
            continue
        paw = ell("Paw%d" % s, tuple(wr + d * 0.07), (0.075, 0.08, 0.07), m["fur"])
        body.append(sdf.paint(paw, solid(hand_col)))
        if kind == "hoof":
            body.append(ell("Hoof%d" % s, tuple(wr + d * 0.13), (0.06, 0.04, 0.055), m["hoof"], rot=rot_to(d)))
        if kind == "claw":
            for j in (-1, 0, 1):
                c = wr + d * 0.14 + Vector((j * 0.035, 0, -0.01))
                body.append(ell("Claw%d_%d" % (s, j), tuple(c), (0.012, 0.03, 0.012), m["claw"], rot=rot_to(d), subdiv=2))

    # ---------- tails (they show from the chase camera) ----------
    fc = solid(sp["fur"])
    tail = sp.get("tail")
    o = Vector((0, -0.6, 0.82))
    if tail == "rat":
        pts = mk.bez(o, o + Vector((0.1, -0.5, 0.5)), o + Vector((0.35, -0.75, 0.15)), 24)
        body.append(tube_fur("Tail", pts, [0.035 - 0.03 * (i / 23) for i in range(24)], m["fur"], solid("f2a5b4")))
    elif tail == "ox":
        pts = mk.bez(o, o + Vector((0, -0.35, 0.1)), o + Vector((0.08, -0.45, -0.1)), 14)
        body.append(tube_fur("Tail", pts, [0.025] * 14, m["fur"], fc))
        body.append(sdf.paint(ell("TailTuft", tuple(pts[-1] + Vector((0, 0, -0.04))), (0.05, 0.05, 0.08), m["fur"]), solid(sp["tuft"])))
    elif tail == "tiger":
        pts = mk.bez(o, o + Vector((0.05, -0.55, 0.15)), o + Vector((0.25, -0.6, 0.6)), 26)
        def ringed(P, N):
            t = np.clip((-P[:, 1] - 0.6) / 0.5 + (P[:, 2] - 0.82) * 0.8, 0, 2)
            dark = (np.sin(t * 22) > 0.5) | (P[:, 2] > 1.3)
            C = np.tile(lin(sp["fur"]), (len(P), 1))
            C[dark] = lin("2a1d14")
            return C
        body.append(tube_fur("Tail", pts, [0.06 - 0.025 * (i / 25) for i in range(26)], m["fur"], ringed))
    elif tail == "rabbit":
        body.append(sdf.paint(ell("Tail", (0, -0.66, 0.8), (0.09, 0.08, 0.085), m["fur"]), solid("ffffff")))
    elif tail == "dragon":
        pts = mk.bez(o, o + Vector((0.1, -0.6, 0.2)), o + Vector((-0.2, -0.75, 0.55)), 26)
        body.append(tube_fur("Tail", pts, [0.11 - 0.09 * (i / 25) for i in range(26)], m["fur"], fc))
        for i in range(4, 24, 4):
            tg = (pts[i + 1] - pts[i - 1]).normalized()
            up = tg.cross(Vector((1, 0, 0))).normalized()
            if up.z < 0:
                up = -up
            body.append(ell("TailSpike%d" % i, tuple(pts[i] + up * (0.1 - 0.003 * i)), (0.015, 0.05, 0.05), m["mane"], rot=rot_to(tg)))
        body.append(ell("TailFlame", tuple(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.06), (0.06, 0.1, 0.05), m["mane"],
                        rot=rot_to(pts[-1] - pts[-2])))
    elif tail == "snake":
        pts = []
        for i in range(48):
            t = i / 47
            a = t * TAU * 1.4
            r = 0.36 - 0.18 * t
            pts.append(Vector((math.sin(a) * r, -0.62 - 0.18 + math.cos(a) * r * 0.6, 0.75 + t * 0.35)))
        def scales(P, N):
            C = np.tile(lin(sp["fur"]), (len(P), 1))
            C[sdf.value_noise(P, 14, 9) > 0.45] = lin(sp["spots"])
            C[N[:, 2] < -0.5] = lin(sp["belly"])
            return C
        body.append(tube_fur("Tail", pts, [0.12 - 0.1 * (i / 47) for i in range(48)], m["fur"], scales))
    elif tail == "horse":
        pts = mk.bez(o, o + Vector((0, -0.25, 0.15)), o + Vector((0.05, -0.45, -0.15)), 16)
        body.append(tube_fur("Tail", pts, [0.06, 0.08] + [0.09 - 0.05 * (i / 13) for i in range(14)], m["fur"], solid(sp["mane"])))
    elif tail == "monkey":
        pts = mk.bez(o, o + Vector((0.2, -0.45, 0.1)), o + Vector((0.1, -0.55, 0.6)), 18)
        c = pts[-1]
        for i in range(1, 14):   # a curl at the end
            a = i / 13 * TAU * 0.8
            pts.append(c + Vector((0, -0.1 + math.cos(a) * 0.1, math.sin(a) * 0.1)))
        body.append(tube_fur("Tail", pts, [0.035 - 0.015 * (i / (len(pts) - 1)) for i in range(len(pts))], m["fur"], fc))
    elif tail == "rooster":
        cols = ["d8352a", "2f7a4a", "1d1d1d", "d8352a", "f39a28"]
        for j in range(5):
            a = (j - 2) * 0.28
            d = Vector((math.sin(a) * 0.5, -0.6, 0.9)).normalized()
            pts = mk.bez(o, o + d * 0.3, o + d * 0.45 + Vector((0, -0.2, -0.05)), 10)
            body.append(tube_fur("Plume%d" % j, pts, [0.05, 0.06, 0.06, 0.055, 0.05, 0.045, 0.04, 0.03, 0.02, 0.005], m["fur"], solid(cols[j])))
    elif tail == "dog":
        pts = mk.bez(o, o + Vector((0, -0.3, 0.3)), o + Vector((0.05, -0.12, 0.42)), 16)
        def tip(P, N):
            C = np.tile(lin(sp["fur"]), (len(P), 1))
            C[P[:, 2] > 1.18] = lin(sp["muzzle_col"])
            return C
        body.append(tube_fur("Tail", pts, [0.05 - 0.02 * (i / 15) for i in range(16)], m["fur"], tip))
    elif tail == "pig":
        pts = [o + Vector((0, -0.05, 0))]
        for i in range(24):
            a = i / 23 * TAU * 1.6
            pts.append(o + Vector((math.sin(a) * 0.05, -0.12 - i * 0.004, 0.05 + math.cos(a) * 0.05 - 0.05)))
        body.append(tube_fur("Tail", pts, [0.02] * len(pts), m["fur"], fc))

    for o in body + head:
        if "Col" not in o.data.color_attributes:
            sdf.paint(o, lambda P, N: np.ones((len(P), 3), dtype=np.float32))
    torso = mk.join(body, "Torso")
    skull = mk.join(head, "Skull")
    name = rid.capitalize() + "Rider"
    root = mk.empty(name)
    mk.parent(torso, root)
    mk.parent(skull, root)
    return root


RIDERS = {"goat": goat}
for _rid in ANIMALS:
    RIDERS[_rid] = (lambda r: (lambda: cute_animal(r)))(_rid)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(RIDERS)
    os.makedirs(ART, exist_ok=True)
    for rid in argv:
        mk.reset()
        root = RIDERS[rid]()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ART, "%s_rider.blend" % rid))
        export_objects([root], OUT)
        print("%s: %s triangles" % (rid, {c.name: mk.triangles(c) for c in root.children}))


if __name__ == "__main__":
    main()
