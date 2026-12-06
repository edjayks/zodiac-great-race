"""Generates the tileable textures the riders use (plain Python: numpy + Pillow, no Blender).

    python3 art/tools/generate_textures.py

Writes to assets/characters/textures/:
    fur_albedo.png, fur_normal.png      soft hair strands with clumps (greyscale; tinted by the
                                        model's vertex colours in Godot)
    silk_albedo.png, silk_normal.png    red silk brocade: woven cloud-and-coin medallions in a
                                        darker red damask with fine gold outlines
Each tile covers about 25 cm of the model (rider_look.gd maps them with triplanar UVs).
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "assets", "characters", "textures")
N = 512
rng = np.random.default_rng(2027)


def fft_blur(img, kernel):
    """Circular (tileable) convolution."""
    k = np.zeros_like(img)
    kh, kw = kernel.shape
    k[:kh, :kw] = kernel
    k = np.roll(k, (-(kh // 2), -(kw // 2)), axis=(0, 1))
    return np.real(np.fft.ifft2(np.fft.fft2(img) * np.fft.fft2(k)))


def line_kernel(length, width, angle):
    s = int(length) | 1
    y, x = np.mgrid[-s:s + 1, -s:s + 1].astype(np.float32)
    c, si = np.cos(angle), np.sin(angle)
    u = x * c + y * si
    v = -x * si + y * c
    k = np.exp(-(v / width) ** 2) * np.clip(1 - np.abs(u) / length, 0, 1)
    return k / k.sum()


def gauss_kernel(r):
    s = int(r * 3)
    y, x = np.mgrid[-s:s + 1, -s:s + 1].astype(np.float32)
    k = np.exp(-(x * x + y * y) / (2 * r * r))
    return k / k.sum()


def norm01(a):
    return (a - a.min()) / (a.max() - a.min() + 1e-9)


def normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(h)], axis=-1)    # OpenGL-style (green up), as Godot expects
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def save(arr, name):
    Image.fromarray(arr).save(os.path.join(OUT, name), optimize=True)
    print("wrote", name)


def fur():
    h = np.zeros((N, N), np.float32)
    for angle, w in ((1.45, 1.0), (1.7, 0.7), (1.25, 0.6)):
        h += w * fft_blur(rng.standard_normal((N, N)).astype(np.float32), line_kernel(22, 1.1, angle))
    h = norm01(h)
    clumps = norm01(fft_blur(rng.standard_normal((N, N)).astype(np.float32), gauss_kernel(14)))
    h = norm01(h * 0.75 + clumps * 0.25)
    albedo = (0.74 + 0.26 * h) * (0.94 + 0.06 * clumps)
    a = (np.clip(albedo, 0, 1) * 255).astype(np.uint8)
    save(np.stack([a, a, a], axis=-1), "fur_albedo.png")
    save(normal_map(h, 9.0), "fur_normal.png")


def silk():
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    motif = np.zeros((N, N), np.float32)     # 1 inside the damask motif
    lines = np.zeros((N, N), np.float32)     # 1 on gold outlines
    P = N / 2                                # two medallions across a tile, staggered rows

    def tile_dist(cx, cy):
        dx = (x - cx + N / 2) % N - N / 2
        dy = (y - cy + N / 2) % N - N / 2
        return dx, dy

    centres = [(i * P + (P / 2 if j % 2 else 0), j * P) for j in range(2) for i in range(2)]
    for cx, cy in centres:
        dx, dy = tile_dist(cx, cy + P / 2)
        r = np.sqrt(dx * dx + dy * dy)
        ang = np.arctan2(dy, dx)
        # medallion: a coin with a square hole, wrapped in four cloud (ruyi) lobes
        lobe_r = 74 + 16 * np.maximum(0, np.cos(4 * ang)) ** 3
        inside = r < lobe_r
        motif = np.maximum(motif, inside.astype(np.float32))
        lines = np.maximum(lines, (np.abs(r - lobe_r) < 2.2).astype(np.float32))
        lines = np.maximum(lines, (np.abs(r - 46) < 2.0).astype(np.float32))
        sq = np.maximum(np.abs(dx), np.abs(dy))
        lines = np.maximum(lines, (np.abs(sq - 15) < 2.0).astype(np.float32))
        # curls inside each lobe
        for k in range(4):
            a = k * np.pi / 2
            lx, ly = dx - np.cos(a) * 66, dy - np.sin(a) * 66
            lr = np.sqrt(lx * lx + ly * ly)
            lines = np.maximum(lines, (np.abs(lr - 11) < 1.8).astype(np.float32))
        # four-petal flowers between medallions
        fx, fy = tile_dist(cx + P / 2, cy)
        fr = np.sqrt(fx * fx + fy * fy)
        fa = np.arctan2(fy, fx)
        petal = fr < 22 * (0.45 + 0.55 * np.abs(np.cos(2 * fa)))
        motif = np.maximum(motif, petal.astype(np.float32))
        lines = np.maximum(lines, (np.abs(fr - 5) < 2.2).astype(np.float32))
    motif = fft_blur(motif, gauss_kernel(1.0))
    lines = np.clip(fft_blur(lines, gauss_kernel(0.7)) * 1.6, 0, 1)
    weave = 0.5 + 0.5 * np.sin(x * np.pi / 2) * np.sin(y * np.pi / 2)
    base = np.array([200, 16, 46], np.float32) / 255
    damask = np.array([150, 10, 32], np.float32) / 255
    gold = np.array([236, 178, 62], np.float32) / 255
    col = base * (1 - motif[..., None]) + damask * motif[..., None]
    col *= (0.95 + 0.05 * weave)[..., None]
    col = col * (1 - lines[..., None]) + gold * lines[..., None]
    save((np.clip(col, 0, 1) * 255).astype(np.uint8), "silk_albedo.png")
    h = motif * 0.4 + lines * 0.8 + weave * 0.08
    save(normal_map(fft_blur(h, gauss_kernel(1.2)), 3.0), "silk_normal.png")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fur()
    silk()
