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
    return np.array(mk.srgb(hexcol), dtype=np.float32)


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


RIDERS = {"goat": goat}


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
