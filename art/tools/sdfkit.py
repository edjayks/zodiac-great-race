"""Organic shapes from signed distance fields (SDF), meshed with marching cubes.

A shape is a function f(P) -> distances, where P is an (N, 3) float array of points in metres
(Blender axes: +Y forward, Z up). Negative is inside. Build shapes from the primitives here,
blend them with smin (smooth union) and smax (smooth cut), then turn them into a Blender mesh
with to_mesh(), which also decimates it to a target triangle count.

Needs numpy and scikit-image (pip install scikit-image).
"""
import numpy as np
from skimage.measure import marching_cubes

import bpy  # noqa: I001
import bmesh


def _v(x):
    return np.asarray(x, dtype=np.float32)


def ellipsoid(c, r, rot=None):
    """Ellipsoid at c with radii r; rot is a 3x3 matrix (local -> world) or None."""
    c, r = _v(c), _v(r)
    R = None if rot is None else np.asarray(rot, dtype=np.float32)

    def f(P):
        q = P - c
        if R is not None:
            q = q @ R
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    return f


def sphere(c, r):
    c = _v(c)
    return lambda P: np.linalg.norm(P - c, axis=1) - r


def round_cone(a, b, r1, r2):
    """A capsule from a (radius r1) to b (radius r2)."""
    a, b = _v(a), _v(b)
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def f(P):
        pa = P - a
        y = pa @ ba
        z = y - l2
        x2 = np.sum((pa * l2 - y[:, None] * ba) ** 2, axis=1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d1 = np.sqrt(x2 + z2) * il2 - r2
        d2 = np.sqrt(x2 + y2) * il2 - r1
        d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
        return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))
    return f


def chain(points, radii):
    """Round cones joined end to end along a polyline."""
    parts = [round_cone(points[i], points[i + 1], radii[i], radii[i + 1]) for i in range(len(points) - 1)]
    return union(*parts)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


def union(*fs, k=0.0):
    def f(P):
        d = fs[0](P)
        for g in fs[1:]:
            e = g(P)
            d = smin(d, e, k) if k > 0 else np.minimum(d, e)
        return d
    return f


def blend(base, add, k):
    return lambda P: smin(base(P), add(P), k)


def cut(base, hole, k=0.0):
    """Subtract hole from base (smoothly when k > 0)."""
    def f(P):
        a, b = base(P), -hole(P)
        if k <= 0:
            return np.maximum(a, b)
        h = np.clip(0.5 - 0.5 * (b - a) / k, 0.0, 1.0)
        return b * (1 - h) + a * h + k * h * (1 - h)
    return f


def displace(base, fn):
    return lambda P: base(P) + fn(P)


def value_noise(P, scale, seed=0):
    """Smooth 3D value noise in about [-1, 1]."""
    rng = np.random.default_rng(seed)
    table = rng.uniform(-1, 1, 4096).astype(np.float32)
    q = P * scale
    i = np.floor(q).astype(np.int64)
    t = q - i
    t = t * t * (3 - 2 * t)

    def h(ix, iy, iz):
        return table[(ix * 73856093 ^ iy * 19349663 ^ iz * 83492791) & 4095]
    x, y, z = i[:, 0], i[:, 1], i[:, 2]
    tx, ty, tz = t[:, 0], t[:, 1], t[:, 2]
    c00 = h(x, y, z) * (1 - tx) + h(x + 1, y, z) * tx
    c10 = h(x, y + 1, z) * (1 - tx) + h(x + 1, y + 1, z) * tx
    c01 = h(x, y, z + 1) * (1 - tx) + h(x + 1, y, z + 1) * tx
    c11 = h(x, y + 1, z + 1) * (1 - tx) + h(x + 1, y + 1, z + 1) * tx
    return (c00 * (1 - ty) + c10 * ty) * (1 - tz) + (c01 * (1 - ty) + c11 * ty) * tz


def to_mesh(name, f, lo, hi, step, mat, target_tris=None, chunk=2_000_000):
    """Mesh the zero surface of f inside the box lo..hi with voxels of `step` metres."""
    lo, hi = _v(lo), _v(hi)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    xs, ys, zs = (lo[i] + np.arange(n[i], dtype=np.float32) * step for i in range(3))
    vol = np.empty(n, dtype=np.float32)
    # evaluate slab by slab (along X) to keep memory bounded
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    slab = np.stack([np.zeros_like(yy).ravel(), yy.ravel(), zz.ravel()], axis=1)
    per = max(1, chunk // len(slab))
    for i0 in range(0, n[0], per):
        i1 = min(n[0], i0 + per)
        P = np.concatenate([slab + np.array([x, 0, 0], dtype=np.float32) for x in xs[i0:i1]])
        vol[i0:i1] = f(P).reshape(i1 - i0, n[1], n[2])
    verts, faces, _, _ = marching_cubes(vol, 0.0, spacing=(step, step, step))
    verts += lo
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces.tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=step * 0.05)
    # marching cubes winds every face the same way: make sure the normals point outwards
    probe = [f for f in bm.faces][:: max(1, len(bm.faces) // 400)]
    out = 0
    for fc in probe:
        c = fc.calc_center_median()
        p = np.array([c + fc.normal * step * 0.75], dtype=np.float32)
        out += 1 if f(p)[0] > 0 else -1
    if out < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if target_tris and len(me.polygons) > target_tris:
        mod = o.modifiers.new("Decimate", "DECIMATE")
        mod.ratio = target_tris / len(me.polygons)
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    for poly in o.data.polygons:
        poly.use_smooth = True
    o.data.materials.append(mat)
    return o


def paint(o, color_fn):
    """Per-vertex colours from color_fn(positions (N,3), normals (N,3)) -> (N,3) linear RGB."""
    me = o.data
    P = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
    Nn = np.array([v.normal[:] for v in me.vertices], dtype=np.float32)
    C = np.clip(color_fn(P, Nn), 0, 1)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    flat = np.concatenate([C, np.ones((len(C), 1), dtype=np.float32)], axis=1).ravel()
    attr.data.foreach_set("color", flat)
    me.color_attributes.active_color = attr
    return o


def surface_along(f, origin, direction, r_max=1.0, iters=30):
    """The first point where f crosses zero going from origin (inside) along direction."""
    o = _v(origin)
    d = _v(direction) / np.linalg.norm(direction)
    lo_t, hi_t = 0.0, r_max
    for _ in range(iters):
        mid = (lo_t + hi_t) / 2
        if f((o + d * mid)[None])[0] < 0:
            lo_t = mid
        else:
            hi_t = mid
    return o + d * lo_t


def top_height(f, x, y, z_hi, z_lo, iters=30):
    """Height of the top surface of f above (x, y), or None if the column misses it."""
    zs = np.linspace(z_hi, z_lo, 80, dtype=np.float32)
    P = np.stack([np.full_like(zs, x), np.full_like(zs, y), zs], axis=1)
    d = f(P)
    inside = np.nonzero(d < 0)[0]
    if len(inside) == 0:
        return None
    j = inside[0]
    if j == 0:
        return float(zs[0])
    a, b = float(zs[j - 1]), float(zs[j])
    for _ in range(iters):
        m = (a + b) / 2
        if f(np.array([[x, y, m]], dtype=np.float32))[0] < 0:
            b = m
        else:
            a = m
    return (a + b) / 2


def top_heights(f, xy, z_hi, z_lo, samples=120, iters=22):
    """Vectorised top_height for many (x, y) columns; NaN where a column misses the shape."""
    xy = _v(xy)
    V = len(xy)
    zs = np.linspace(z_hi, z_lo, samples, dtype=np.float32)
    P = np.empty((V, samples, 3), dtype=np.float32)
    P[:, :, 0] = xy[:, 0:1]
    P[:, :, 1] = xy[:, 1:2]
    P[:, :, 2] = zs[None, :]
    d = f(P.reshape(-1, 3)).reshape(V, samples)
    ins = d < 0
    hit = ins.any(axis=1)
    j = np.argmax(ins, axis=1)
    a = zs[np.maximum(j - 1, 0)].copy()
    b = zs[j].copy()
    for _ in range(iters):
        m = (a + b) / 2
        q = np.stack([xy[:, 0], xy[:, 1], m], axis=1)
        inside = f(q) < 0
        b = np.where(inside, m, b)
        a = np.where(inside, a, m)
    out = (a + b) / 2
    out[~hit] = np.nan
    return out
