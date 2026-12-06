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

def goat():
    m = {
        "fur": mk.material("Fur", "f6f0e2", 0.85),
        "muzzle": mk.material("Muzzle", "fffaf2", 0.8),
        "pink": mk.material("Pink", "f4a3ae", 0.7),
        "nose": mk.material("Nose", "7a4048", 0.5),
        "eye": mk.material("Eye", "15100f", 0.15),
        "shine": mk.material("Shine", "ffffff", 0.2),
        "horn": mk.material("Horn", "dcc48e", 0.55),
        "gold": mk.material("Gold", "e8b23a", 0.3, 0.85),
        "robe": mk.material("Silk", "c8102e", 0.42),
        "robe_dark": mk.material("SilkDark", "8c0c1e", 0.5),
        "jade": mk.material("Jade", "2f9e7e", 0.3),
        "pearl": mk.material("Pearl", "fff6e6", 0.25),
        "cape": mk.material("Cape", "b50e28", 0.5, double_sided=True),
        "hoof": mk.material("Hoof", "5a4638", 0.5),
    }
    body, head = [], []

    # --- robe: an imperial dragon-robe silhouette, flared at the hem ---
    BC = (0.0, -0.35)
    body.append(lathe("Robe", [(0.0, 0.62), (0.47, 0.62), (0.49, 0.68), (0.45, 0.82), (0.41, 0.98), (0.385, 1.15),
                               (0.37, 1.32), (0.33, 1.45), (0.24, 1.55), (0.15, 1.6), (0.0, 1.62)], m["robe"], BC))
    # hem: a dark band with a gold edge, plus wave-pattern scallops (海水江崖) in gold
    body.append(lathe("HemBand", [(0.495, 0.635), (0.5, 0.7), (0.485, 0.76)], m["robe_dark"], BC))
    body.append(ring("HemGold", BC, 0.5, 0.64, 0.022, m["gold"]))
    body.append(ring("HemGold2", BC, 0.488, 0.765, 0.016, m["gold"]))
    for k in range(18):
        a = k / 18 * TAU
        body.append(mk.sphere("Wave%d" % k, (BC[0] + math.sin(a) * 0.5, BC[1] + math.cos(a) * 0.5, 0.7), 0.035,
                              m["gold"], squash=(1, 1, 0.7), subdiv=1))
    # jade belt with gold plaques
    body.append(ring("Belt", BC, 0.415, 0.96, 0.04, m["robe_dark"], sides=10))
    for k in range(9):
        a = (k - 4) / 9 * math.pi * 1.1
        p = (BC[0] + math.sin(a) * 0.455, BC[1] + math.cos(a) * 0.455, 0.96)
        body.append(mk.box("Plaque%d" % k, p, (0.075, 0.025, 0.065), m["gold" if k % 2 else "jade"],
                           rot=Matrix.Rotation(-a, 3, "Z"), bevel=0.008))
    # chest: a big gold cash coin medallion
    body += coin("Coin", (0.0, 0.03, 1.17), 0.13, (m["gold"], m["robe_dark"]))
    # frog buttons below the belt
    for z in (0.82, 0.88):
        body.append(mk.sphere("Frog%.2f" % z, (0.0, BC[1] + 0.445, z), 0.028, m["gold"], subdiv=1))
    # cloud collar in two layers (gold, then jade), with pearl drops at the lobe tips
    body.append(lobed_collar("CollarGold", BC, 0.16, 0.56, 8, 0.1, 1.66, 0.72, m["gold"]))
    body.append(lobed_collar("CollarJade", BC, 0.16, 0.44, 8, 0.08, 1.69, 0.72, m["jade"], phase=TAU / 16))
    body.append(lobed_collar("CollarRed", BC, 0.16, 0.32, 8, 0.05, 1.715, 0.72, m["robe"]))
    for k in range(8):
        a = k / 8 * TAU
        r = 0.56
        p = (BC[0] + math.sin(a) * r, BC[1] + math.cos(a) * r, 1.66 - 0.72 * (r - 0.16) - 0.05)
        body.append(mk.sphere("Drop%d" % k, p, 0.03, m["pearl"], subdiv=2))
    # mandarin collar
    body.append(lathe("Collar", [(0.17, 1.62), (0.175, 1.7), (0.16, 1.72)], m["gold"], BC))

    # --- sleeves: wide bell sleeves with gold cuffs, hooves resting forward ---
    for s in (-1, 1):
        sh = (s * 0.3, -0.33, 1.42)
        wr = (s * 0.34, 0.18, 1.08)
        pts = mk.bez(sh, (s * 0.5, -0.2, 1.2), wr, 9)
        body.append(smooth(mk.tube("Sleeve%d" % s, pts, [0.115 + 0.03 * (i / 8) ** 2 for i in range(9)], 12, m["robe"])))
        t = (pts[-1] - pts[-2]).normalized()
        body.append(smooth(mk.tube("Cuff%d" % s, [pts[-1] - t * 0.05, pts[-1] + t * 0.01], [0.15, 0.155], 14, m["gold"])))
        body.append(ell("Hoof%d" % s, tuple(pts[-1] + t * 0.07), (0.085, 0.09, 0.085), m["fur"]))
        body.append(ell("HoofTip%d" % s, tuple(pts[-1] + t * 0.13), (0.07, 0.04, 0.06), m["hoof"]))

    # --- cape, flowing back over the kart, with a gold hem ---
    def billow(u, v):
        return Vector((0, -0.14 * math.sin(math.pi * u) * v - 0.03 * math.sin(u * TAU * 2) * v, 0))
    cape = mk.quad_panel("Cape", [(-0.3, -0.62, 1.58), (0.3, -0.62, 1.58), (0.52, -1.0, 0.95), (-0.52, -1.0, 0.95)],
                         m["cape"], subdiv=10, wave=billow)
    body.append(smooth(cape))
    hem = [Vector((-0.52 + 1.04 * u, -1.0, 0.95)) + billow(u, 1.0) for u in (i / 20 for i in range(21))]
    body.append(smooth(mk.tube("CapeHem", hem, [0.022] * len(hem), 8, m["gold"])))

    # --- head ---
    HC, HR = (0.0, -0.18, 1.98), (0.47, 0.44, 0.42)
    head.append(ell("Skull", HC, HR, m["fur"], subdiv=4))
    # muzzle and a cream chin
    MC = (0.0, 0.17, 1.86)
    head.append(ell("Muzzle", MC, (0.25, 0.2, 0.17), m["muzzle"]))
    head.append(ell("Nose", surf(MC, (0.25, 0.2, 0.17), (0, 1, 0.55)), (0.07, 0.04, 0.045), m["nose"]))
    smile = [surf(MC, (0.25, 0.2, 0.17), (x, 1, -0.35)) for x in (-0.35, -0.15, 0.0, 0.15, 0.35)]
    head.append(mk.tube("Smile", smile, [0.012] * 5, 6, m["nose"]))
    # beard tuft
    head.append(smooth(mk.tube("Beard", [(0, 0.18, 1.7), (0, 0.2, 1.6), (0, 0.17, 1.5), (0, 0.14, 1.43)],
                                [0.07, 0.065, 0.04, 0.005], 10, m["muzzle"])))
    # eyes with a sparkle, rosy cheeks
    for s in (-1, 1):
        e = surf(HC, HR, (s * 0.42, 0.85, 0.2))
        head.append(ell("Eye%d" % s, tuple(e), (0.075, 0.05, 0.09), m["eye"], rot=Matrix.Rotation(s * 0.45, 3, "Z")))
        head.append(ell("Shine%d" % s, tuple(e + Vector((s * 0.02, 0.04, 0.035))), (0.024, 0.02, 0.024), m["shine"], subdiv=2))
        c = surf(HC, HR, (s * 0.62, 0.7, -0.2))
        head.append(ell("Cheek%d" % s, tuple(c), (0.08, 0.035, 0.05), m["pink"], rot=Matrix.Rotation(s * 0.75, 3, "Z"), subdiv=2))
        # floppy ears, drooping sideways, pink inside
        ec = Vector(surf(HC, HR, (s, 0.45, -0.3))) + Vector((s * 0.1, 0.02, -0.05))
        rot = Matrix.Rotation(s * -0.7, 3, "Y") @ Matrix.Rotation(s * 0.5, 3, "Z")
        head.append(ell("Ear%d" % s, tuple(ec), (0.2, 0.08, 0.075), m["fur"], rot=rot))
        head.append(ell("EarIn%d" % s, tuple(ec + Vector((s * 0.01, 0.035, 0.0))), (0.16, 0.05, 0.05), m["pink"], rot=rot, subdiv=2))

    # ram horns: spirals curling back and down, ringed with gold, red beads at the tips
    for s in (-1, 1):
        # the spiral starts on top of the head and coils beside it, over the ears
        cen = Vector((0, -0.3, 2.12))
        base = Vector((0, -0.12, 2.36))
        r0 = (base - cen).length
        a0 = math.atan2(base.z - cen.z, base.y - cen.y)
        pts, rads = [], []
        n = 26
        for i in range(n):
            t = i / (n - 1)
            a = a0 + t * math.radians(330)
            r = r0 * (1 - 0.6 * t)
            x = s * (0.18 + 0.36 * (1 - (1 - min(1.0, t * 1.6)) ** 2))
            pts.append(Vector((x, cen.y + math.cos(a) * r, cen.z + math.sin(a) * r)))
            rads.append(0.085 * (1 - t) + 0.022 * t)
        head.append(smooth(mk.tube("Horn%d" % s, pts, rads, 12, m["horn"])))
        for i in (4, 9):
            tg = (pts[i + 1] - pts[i - 1]).normalized()
            head.append(smooth(mk.tube("HornRing%d_%d" % (s, i), [pts[i] - tg * 0.025, pts[i] + tg * 0.025],
                                       [rads[i] * 1.18] * 2, 14, m["gold"])))
        tip = pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.03
        head.append(mk.sphere("HornCap%d" % s, tuple(tip), 0.035, m["gold"], subdiv=2))
        head.append(smooth(mk.tube("Tassel%d" % s, [tip, tip + Vector((0, 0, -0.06)), tip + Vector((0, 0, -0.16))],
                                   [0.012, 0.03, 0.045], 8, m["robe"])))

    # a gold crown (金冠) with jewelled cloud petals and a big red pearl on top
    top = surf(HC, HR, (0, -0.1, 1))
    cz = top.z - 0.07
    head.append(lathe("CrownBand", [(0.16, cz), (0.175, cz + 0.05), (0.185, cz + 0.11), (0.17, cz + 0.12)],
                      m["gold"], (0, top.y), segs=32))
    for k in range(7):
        a = (k - 3) / 7 * math.pi * 1.25
        p = Vector((math.sin(a) * 0.17, top.y + math.cos(a) * 0.17, cz + 0.17))
        rot = Matrix.Rotation(-a, 3, "Z")
        big = k % 2 == 1 or k == 3
        sz = (0.065, 0.02, 0.1) if big else (0.05, 0.018, 0.075)
        head.append(ell("Petal%d" % k, tuple(p), sz, m["gold"], rot=rot, subdiv=2))
        head.append(ell("Gem%d" % k, tuple(p + rot @ Vector((0, 0.02, 0.01))), (0.025, 0.012, 0.03),
                        m["robe"] if k != 3 else m["jade"], rot=rot, subdiv=2))
    head.append(mk.cylinder("CrownStem", (0, top.y, cz + 0.2), 0.03, 0.02, 0.14, m["gold"], segments=12))
    head.append(ell("CrownPearl", (0, top.y, cz + 0.32), (0.07, 0.07, 0.075), m["robe"]))
    head.append(ell("CrownTip", (0, top.y, cz + 0.405), (0.025, 0.025, 0.03), m["gold"], subdiv=2))
    # pearl strings (步摇) swinging from the crown's sides
    for s in (-1, 1):
        for j in range(4):
            head.append(mk.sphere("Bead%d_%d" % (s, j), (s * 0.19, top.y - 0.02, cz + 0.06 - j * 0.055),
                                  0.02 if j < 3 else 0.03, m["pearl"] if j < 3 else m["robe"], subdiv=1))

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
