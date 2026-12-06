"""Generates the kart: an ancient Chinese chariot with four spoked wheels (no horse), in three themes.

    WARNING: re-running this overwrites art/karts/kart_*.blend, including any hand edits.
    After the first run, treat the .blend files as the source and edit them in Blender.

Run with Blender 5.3 (or the `bpy` Python module):
    blender --background --python art/tools/generate_karts.py

Each theme is one .blend in art/karts/ holding an empty named Kart<Theme> with these children:
    Body        everything that doesn't spin, as one mesh
    WheelFL, WheelFR, WheelRL, WheelRR
                one mesh per wheel, origin at the wheel centre, axle along X (the game spins them)
Materials named "Paint" and "PaintDark" are recoloured in the game with the character's kart
colour (and a darker shade of it). All other materials keep their colours.

Layout (Blender axes, metres): +Y is forward, Z up, X to the right. The carriage floor is at
about 0.62 m, which is where the rider scenes expect to sit.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
import meshkit as mk  # noqa: E402
from export_glb import export_objects  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ART = os.path.join(ROOT, "art", "karts")
OUT = os.path.join(ROOT, "assets", "karts", "models")
TAU = math.tau

FRONT_Y, REAR_Y = 1.0, -0.95        # axle positions
FRONT_R, REAR_R = 0.42, 0.5         # big rear wheels, chariot style
WHEEL_X = 0.98
FLOOR_Z = 0.62


def mats():
    return {
        "paint": mk.material("Paint", "c4161c", 0.35),
        "paint_dark": mk.material("PaintDark", "8a0f14", 0.45),
        "gold": mk.material("Gold", "e8b23a", 0.3, 0.85),
        "bronze": mk.material("Bronze", "9c7a34", 0.4, 0.8),
        "wood": mk.material("Wood", "7a4a26", 0.8),
        "wood_dark": mk.material("WoodDark", "4a2c17", 0.85),
        "white": mk.material("White", "fff8ee", 0.6),
        "black": mk.material("Black", "141010", 0.3),
    }


# ---------- shared chariot ----------

def wheel(name, r, m, spokes=14, segs=32, width=0.13):
    """Spoked wooden wheel with a bronze hub and tyre band; axle along X, centred on the origin."""
    parts = []
    ri = r - 0.085
    hw = width / 2
    import bmesh
    bm = bmesh.new()
    rings = []
    for i in range(segs):
        a = i / segs * TAU
        c, s = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((x, c * R, s * R)) for (x, R) in ((-hw, r), (hw, r), (hw, ri), (-hw, ri))])
    for i in range(segs):
        a, b = rings[i], rings[(i + 1) % segs]
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    parts.append(mk.obj_from_bm(bm, name + "Rim", m["wood"]))
    # bronze tyre band
    bm = bmesh.new()
    rings = []
    for i in range(segs):
        a = i / segs * TAU
        c, s = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((x, c * R, s * R)) for (x, R) in ((-hw * 0.7, r + 0.012), (hw * 0.7, r + 0.012), (hw * 0.7, r - 0.01), (-hw * 0.7, r - 0.01))])
    for i in range(segs):
        a, b = rings[i], rings[(i + 1) % segs]
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    parts.append(mk.obj_from_bm(bm, name + "Band", m["bronze"]))
    for k in range(spokes):
        a = k / spokes * TAU
        mid = (0.1 + ri) / 2
        parts.append(mk.box(name + "Spoke%d" % k, (0, math.cos(a) * mid, math.sin(a) * mid), (0.035, ri - 0.1, 0.045), m["wood_dark"],
                            rot=Matrix.Rotation(a, 3, "X")))
    parts.append(mk.cylinder(name + "Hub", (0, 0, 0), 0.12, 0.12, width * 2.4, m["bronze"], axis="X", segments=14))
    parts.append(mk.cylinder(name + "HubCapL", (-width * 1.35, 0, 0), 0.08, 0.05, 0.08, m["gold"], axis="X", segments=12, rot=Matrix.Rotation(math.pi, 3, "Z")))
    parts.append(mk.cylinder(name + "HubCapR", (width * 1.35, 0, 0), 0.08, 0.05, 0.08, m["gold"], axis="X", segments=12))
    return mk.join(parts, name)


def chariot_body(m, rear_wall=0.24):
    """Carriage box (舆) with lacquered walls and gold rails, under-frame, axles and the curved shaft (辕)."""
    p = []
    L0, L1 = -1.15, 0.95              # box from rear to front
    hx = 0.72
    top = FLOOR_Z + 0.42
    p.append(mk.box("Floor", (0, (L0 + L1) / 2, FLOOR_Z), (hx * 2, L1 - L0, 0.1), m["paint_dark"], bevel=0.015))
    # side walls
    for s in (-1, 1):
        p.append(mk.box("Wall%+d" % s, (s * (hx - 0.03), (L0 + L1) / 2, (FLOOR_Z + top) / 2 + 0.03), (0.06, L1 - L0, top - FLOOR_Z), m["paint"], bevel=0.012))
        p.append(mk.box("Rail%+d" % s, (s * (hx - 0.03), (L0 + L1) / 2, top + 0.05), (0.1, L1 - L0 + 0.06, 0.07), m["gold"], bevel=0.012))
        p.append(mk.box("Trim%+d" % s, (s * (hx + 0.002), (L0 + L1) / 2, FLOOR_Z + 0.2), (0.012, L1 - L0 - 0.1, 0.04), m["gold"]))
        p.append(mk.box("Beam%+d" % s, (s * 0.45, (L0 + L1) / 2 - 0.05, FLOOR_Z - 0.1), (0.1, L1 - L0 + 0.15, 0.1), m["wood_dark"], bevel=0.01))
        for y in (L0, L1):
            p.append(mk.box("Post%+d%+.0f" % (s, y), (s * (hx - 0.03), y, top - 0.02), (0.11, 0.11, 0.18), m["gold"], bevel=0.015))
    # front wall (taller, curved top suggested by a raised middle rail)
    fh = 0.55
    p.append(mk.box("FrontWall", (0, L1 - 0.03, FLOOR_Z + fh / 2 + 0.03), (hx * 2, 0.06, fh), m["paint"], bevel=0.012))
    p.append(mk.box("FrontRail", (0, L1 - 0.03, FLOOR_Z + fh + 0.06), (hx * 2 + 0.06, 0.1, 0.07), m["gold"], bevel=0.012))
    p.append(mk.box("FrontCrest", (0, L1 - 0.03, FLOOR_Z + fh + 0.14), (0.5, 0.08, 0.1), m["gold"], bevel=0.02))
    # low rear wall so the chase camera can see the rider
    p.append(mk.box("RearWall", (0, L0 + 0.03, FLOOR_Z + rear_wall / 2 + 0.03), (hx * 2, 0.06, rear_wall), m["paint"], bevel=0.012))
    p.append(mk.box("RearRail", (0, L0 + 0.03, FLOOR_Z + rear_wall + 0.06), (hx * 2 + 0.06, 0.1, 0.07), m["gold"], bevel=0.012))
    # axles
    p.append(mk.cylinder("AxleFront", (0, FRONT_Y, FRONT_R), 0.05, 0.05, WHEEL_X * 2 + 0.1, m["wood_dark"], axis="X", segments=10))
    p.append(mk.cylinder("AxleRear", (0, REAR_Y, REAR_R), 0.055, 0.055, WHEEL_X * 2 + 0.1, m["wood_dark"], axis="X", segments=10))
    for y, z in ((FRONT_Y, FRONT_R), (REAR_Y, REAR_R)):
        p.append(mk.box("Strut%+.1f" % y, (0, y, (z + FLOOR_Z) / 2 - 0.03), (hx * 1.6, 0.08, FLOOR_Z - z + 0.12), m["wood_dark"]))
    return p, (L0, L1, hx, top)


def shaft(m, tip):
    """The curved draught pole (辕) rising forward from under the carriage."""
    pts = mk.bez((0, 0.6, FLOOR_Z - 0.08), (0, 1.75, FLOOR_Z - 0.12), tip, 9)
    radii = [0.065 - 0.025 * (i / 8) for i in range(9)]
    return [mk.tube("Shaft", pts, radii, 10, m["wood"]),
            mk.cylinder("ShaftFerrule", Vector(tip), 0.05, 0.05, 0.08, m["gold"], axis="Y", segments=10)]


def wheels(m):
    out = []
    for nm, x, y, r in (("WheelFL", -WHEEL_X, FRONT_Y, FRONT_R), ("WheelFR", WHEEL_X, FRONT_Y, FRONT_R),
                        ("WheelRL", -WHEEL_X, REAR_Y, REAR_R), ("WheelRR", WHEEL_X, REAR_Y, REAR_R)):
        w = wheel(nm, r, m)
        w.location = (x, y, r)
        out.append(w)
    return out


# ---------- themes ----------

def theme_imperial(m, box):
    """御车 Imperial: crossbar with bells, side medallions, twin pennants."""
    L0, L1, hx, top = box
    p = shaft(m, (0, 2.2, 1.05))
    p.append(mk.cylinder("Crossbar", (0, 2.2, 1.05), 0.04, 0.04, 0.95, m["wood_dark"], axis="X", segments=10))
    for s in (-1, 1):
        p.append(mk.sphere("CrossbarCap%+d" % s, (s * 0.49, 2.2, 1.05), 0.06, m["gold"], subdiv=2))
        p.append(mk.cylinder("BellCord%+d" % s, (s * 0.3, 2.2, 0.98), 0.012, 0.012, 0.12, m["gold"], segments=6))
        p.append(mk.sphere("Bell%+d" % s, (s * 0.3, 2.2, 0.9), 0.065, m["gold"], squash=(1, 1, 1.15), subdiv=2))
        # round gold medallion on each side wall
        p.append(mk.cylinder("Medallion%+d" % s, (s * (hx + 0.012), (L0 + L1) / 2, FLOOR_Z + 0.24), 0.15, 0.15, 0.02, m["gold"], axis="X", segments=20))
        p.append(mk.cylinder("MedallionCore%+d" % s, (s * (hx + 0.024), (L0 + L1) / 2, FLOOR_Z + 0.24), 0.07, 0.07, 0.02, m["paint_dark"], axis="X", segments=16))
        # pennant pole and flag (faces backwards so it reads from the chase camera)
        px, py = s * (hx - 0.05), L0 + 0.06
        p.append(mk.cylinder("FlagPole%+d" % s, (px, py, 1.55), 0.025, 0.02, 1.7, m["wood_dark"], segments=8))
        p.append(mk.sphere("FlagFinial%+d" % s, (px, py, 2.42), 0.05, m["gold"], subdiv=2))
        flag = mk.material("Flag", "f6c344", 0.6, double_sided=True)
        trim = mk.material("FlagTrim", "c4161c", 0.6, double_sided=True)
        wave = lambda u, v, s=s: Vector((0, 0.04 * math.sin(u * 5.0), 0))  # noqa: E731
        p.append(mk.quad_panel("Flag%+d" % s, [(px, py, 2.32), (px + s * 0.42, py, 2.24), (px + s * 0.42, py, 2.02), (px, py, 1.94)], flag, subdiv=3, wave=wave))
        p.append(mk.quad_panel("FlagTrim%+d" % s, [(px + s * 0.42, py - 0.002, 2.24), (px + s * 0.5, py - 0.002, 2.13), (px + s * 0.5, py - 0.002, 2.13), (px + s * 0.42, py - 0.002, 2.02)], trim, subdiv=1))
    return p


def theme_dragon(m, box):
    """龙车 Dragon: dragon-head prow, scales along the sides, curling tail."""
    L0, L1, hx, top = box
    rng = random.Random(8)
    gold = m["gold"]
    p = shaft(m, (0, 2.05, 1.0))
    hx0, hy, hz = 0, 2.25, 1.12
    p.append(mk.sphere("DragonSkull", (hx0, hy, hz + 0.05), 0.24, gold, squash=(1, 1.25, 0.9), subdiv=3))
    p.append(mk.cylinder("DragonSnout", (hx0, hy + 0.3, hz), 0.15, 0.1, 0.36, gold, axis="Y", segments=14))
    p.append(mk.sphere("DragonNose", (hx0, hy + 0.49, hz + 0.02), 0.1, gold, squash=(1.3, 0.8, 0.8), subdiv=2))
    p.append(mk.box("DragonJaw", (hx0, hy + 0.3, hz - 0.13), (0.22, 0.4, 0.06), m["paint_dark"], rot=Matrix.Rotation(-0.25, 3, "X"), bevel=0.02))
    for s in (-1, 1):
        p.append(mk.sphere("DragonEye%+d" % s, (s * 0.13, hy + 0.12, hz + 0.14), 0.06, m["white"], subdiv=2))
        p.append(mk.sphere("DragonPupil%+d" % s, (s * 0.165, hy + 0.15, hz + 0.15), 0.032, m["black"], subdiv=2))
        p.append(mk.tube("DragonHorn%+d" % s, mk.bez((s * 0.08, hy - 0.05, hz + 0.25), (s * 0.12, hy - 0.2, hz + 0.45), (s * 0.2, hy - 0.42, hz + 0.55), 6),
                         [0.045, 0.04, 0.033, 0.026, 0.018, 0.008], 8, m["bronze"]))
        p.append(mk.tube("DragonWhisker%+d" % s, mk.bez((s * 0.1, hy + 0.47, hz), (s * 0.35, hy + 0.5, hz - 0.05), (s * 0.45, hy + 0.25, hz - 0.2), 6),
                         [0.018, 0.016, 0.014, 0.011, 0.008, 0.004], 6, gold))
        for t in range(3):
            p.append(mk.cylinder("DragonTooth%+d_%d" % (s, t), (s * 0.08, hy + 0.2 + t * 0.1, hz - 0.08), 0.022, 0.0, 0.07, m["white"], segments=6,
                                 rot=Matrix.Rotation(math.pi, 3, "X")))
    for k in range(6):
        a = (k - 2.5) * 0.32
        p.append(mk.cylinder("DragonMane%d" % k, (math.sin(a) * 0.2, hy - 0.2 - abs(a) * 0.05, hz + 0.18 + math.cos(a) * 0.05), 0.07, 0.0, 0.3, m["paint"], segments=8,
                             rot=Matrix.Rotation(-0.9, 3, "X") @ Matrix.Rotation(a * 0.8, 3, "Y")))
    # scales: overlapping bumps on both side walls
    for s in (-1, 1):
        for row in range(3):
            for col in range(8):
                y = L0 + 0.18 + col * 0.24 + (0.12 if row % 2 else 0)
                if y > L1 - 0.1:
                    continue
                p.append(mk.sphere("Scale%+d_%d_%d" % (s, row, col), (s * (hx + 0.005), y, FLOOR_Z + 0.08 + row * 0.11), 0.085, m["paint_dark"],
                                   squash=(0.35, 1, 0.75), subdiv=1))
    # curling tail with gold fins
    tail = mk.bez((0, L0 - 0.02, FLOOR_Z + 0.25), (0, L0 - 0.75, FLOOR_Z + 0.2), (0, L0 - 0.6, FLOOR_Z + 1.0), 10)
    p.append(mk.tube("DragonTail", tail, [0.11 - 0.095 * (i / 9) for i in range(10)], 10, m["paint"]))
    for k, i in enumerate((2, 4, 6, 8)):
        q = tail[i]
        p.append(mk.cylinder("TailFin%d" % k, (q.x, q.y, q.z + 0.08), 0.06, 0.0, 0.18, gold, segments=6, rot=Matrix.Rotation(0.5, 3, "X")))
    for k in range(5):
        a = k / 5 * TAU
        q = tail[-1]
        p.append(mk.cylinder("TailTuft%d" % k, (q.x + math.cos(a) * 0.05, q.y + math.sin(a) * 0.05, q.z + 0.1), 0.045, 0.0, 0.22, gold, segments=6,
                             rot=Matrix.Rotation(math.cos(a) * 0.5, 3, "Y") @ Matrix.Rotation(-math.sin(a) * 0.5, 3, "X")))
    return p


def theme_lion(m, box):
    """醒狮车 Lion Dance: lion-dance head on the front, fur trim, fluffy tail."""
    L0, L1, hx, top = box
    rng = random.Random(3)
    fur = mk.material("Fur", "fff6e6", 0.95)
    p = shaft(m, (0, 1.5, 0.95))
    cx, cy, cz = 0, 1.55, 1.08
    p.append(mk.sphere("LionHead", (cx, cy, cz), 0.42, m["paint"], squash=(1.1, 0.95, 0.85), subdiv=3))
    p.append(mk.sphere("LionMouth", (cx, cy + 0.33, cz - 0.17), 0.2, mk.material("LionMouth", "6e0a12", 0.6), squash=(1.25, 0.35, 0.55), subdiv=2))
    p.append(mk.sphere("LionLip", (cx, cy + 0.36, cz - 0.05), 0.18, m["gold"], squash=(1.4, 0.35, 0.3), subdiv=2))
    for s in (-1, 1):
        p.append(mk.sphere("LionEye%+d" % s, (s * 0.17, cy + 0.33, cz + 0.12), 0.1, m["white"], subdiv=2))
        p.append(mk.sphere("LionPupil%+d" % s, (s * 0.18, cy + 0.41, cz + 0.12), 0.05, m["black"], subdiv=2))
        p.append(mk.sphere("LionLid%+d" % s, (s * 0.17, cy + 0.3, cz + 0.2), 0.12, m["gold"], squash=(1.1, 0.8, 0.45), subdiv=2))
        p.append(mk.sphere("LionEar%+d" % s, (s * 0.33, cy - 0.05, cz + 0.28), 0.12, m["paint"], squash=(0.6, 0.6, 1.0), subdiv=2))
        p.append(mk.sphere("LionEarFur%+d" % s, (s * 0.36, cy - 0.02, cz + 0.38), 0.07, fur, subdiv=2, jitter=0.15, rng=rng))
    p.append(mk.cylinder("LionHorn", (cx, cy + 0.12, cz + 0.42), 0.07, 0.0, 0.26, m["gold"], segments=10, rot=Matrix.Rotation(0.35, 3, "X")))
    p.append(mk.cylinder("LionMirror", (cx, cy + 0.36, cz + 0.27), 0.07, 0.07, 0.02, mk.material("Mirror", "dfe6ea", 0.1, 0.95), axis="Y", segments=16))
    # white fur beard and trim around the face
    for k in range(16):
        a = math.pi * (0.05 + 0.9 * k / 15)
        p.append(mk.sphere("Beard%d" % k, (math.cos(a) * 0.36, cy + 0.27, cz - 0.08 - math.sin(a) * 0.22), 0.07, fur, subdiv=2, jitter=0.18, rng=rng))
    # fur puffs along the carriage rails
    for s in (-1, 1):
        for k in range(7):
            y = L0 + 0.15 + k * (L1 - L0 - 0.3) / 6
            p.append(mk.sphere("RailFur%+d_%d" % (s, k), (s * (hx - 0.03), y, top + 0.11), 0.1, fur, squash=(1, 1.4, 0.8), subdiv=2, jitter=0.15, rng=rng))
    # fluffy tail
    for k in range(7):
        a = k / 7 * TAU
        p.append(mk.sphere("Tail%d" % k, (math.cos(a) * 0.12, L0 - 0.15 + math.sin(a) * 0.05, FLOOR_Z + 0.42 + math.sin(a) * 0.1), 0.11,
                           fur if k % 2 else m["paint"], subdiv=2, jitter=0.2, rng=rng))
    return p


THEMES = {
    "imperial": ("KartImperial", theme_imperial),
    "dragon": ("KartDragon", theme_dragon),
    "lion": ("KartLion", theme_lion),
}


def build(theme):
    name, fn = THEMES[theme]
    mk.reset()
    m = mats()
    body_parts, box = chariot_body(m)
    body = mk.join(body_parts + fn(m, box), "Body")
    root = mk.empty(name)
    mk.parent(body, root)
    for w in wheels(m):
        mk.parent(w, root)
    return root


def main():
    os.makedirs(ART, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for theme in THEMES:
        root = build(theme)
        import bpy
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ART, "kart_%s.blend" % theme))
        export_objects([root], OUT)
        tris = {c.name: mk.triangles(c) for c in root.children}
        print("%s: %d triangles %s" % (theme, sum(tris.values()), tris))


if __name__ == "__main__":
    main()
