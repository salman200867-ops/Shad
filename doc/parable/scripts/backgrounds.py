"""
backgrounds.py — painted plates for each shot of the parable reel.

A Plate is a stack of layers with depths, so the camera gets real parallax
instead of a flat zoom. Everything here is drawn by code: gradients, puff
clouds, silhouette masks, grids of windows, a ceiling fan, a crane.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np
import cv2
from PIL import Image, ImageDraw

import ghibli as g


@dataclass
class Layer:
    rgb: np.ndarray
    a: np.ndarray
    depth: float = 1.0


@dataclass
class Plate:
    w: int
    h: int
    layers: list[Layer] = field(default_factory=list)

    def add(self, rgb, a, depth=1.0):
        self.layers.append(Layer(rgb, a, depth))
        return self

    def render(self, out_w, out_h, cx, cy, zoom, drift=(0.0, 0.0),
               first: int = 0, last: int | None = None,
               base: np.ndarray | None = None) -> np.ndarray:
        """Composite layers [first:last]. `base` lets a caller slide characters
        between two groups of layers (people behind the table, in front of the wall)."""
        img = np.zeros((out_h, out_w, 3), np.float32) if base is None else base
        for L in self.layers[first:last]:
            r = g.sample(L.rgb, out_w, out_h, cx, cy, zoom, depth=L.depth, drift=drift)
            if L.a is None:
                img = r
            else:
                a = g.sample(L.a, out_w, out_h, cx, cy, zoom, depth=L.depth, drift=drift)
                img = g.over(img, r, a)
        return img


def _pil(w, h):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _np(im, *, soften=0.6):
    arr = np.asarray(im, np.float32) / 255.0
    return arr[..., :3], g.blur(arr[..., 3], soften)


def _c(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


# ============================================================ 1. the building, dusk


def chawl_dusk(W: int, H: int, *, seed: int = 11) -> Plate:
    p = Plate(W, H)
    sky = g.paint_sky(H, W, [(0.0, "#1f3f6b"), (0.30, "#4d6f99"), (0.58, "#c98f7e"),
                             (0.80, "#f0b07a"), (1.0, "#f7d2a0")],
                      seed=seed, sun=(0.17, 0.70), sun_strength=0.46, haze=0.22)
    p.add(sky, None, 0.06)
    cr, ca = g.paint_clouds(H, W, seed=seed + 2, light="#ffe7c8", mid="#e2b79c", shade="#9a7c90",
                            sun_dir=(-0.80, -0.58),
                            clouds=[dict(x=0.20, y=0.40, w=0.50, h=0.12, puffs=13),
                                    dict(x=0.74, y=0.33, w=0.42, h=0.10, puffs=11)])
    p.add(cr, ca * 0.92, 0.10)

    # far skyline
    im, d = _pil(W, H)
    rng = np.random.default_rng(seed + 5)
    x = -20
    while x < W + 40:
        bw = rng.integers(int(W * 0.03), int(W * 0.09))
        bh = rng.integers(int(H * 0.07), int(H * 0.20))
        top = int(H * 0.64) - bh
        d.rectangle([x, top, x + bw, int(H * 0.70)], fill=_c("#4a5a79"))
        if rng.random() < 0.4:
            d.rectangle([x + bw * 0.3, top - bh * 0.22, x + bw * 0.7, top], fill=_c("#4a5a79"))
        x += bw + rng.integers(2, 14)
    p.add(*_np(im, soften=0.9), 0.22)

    # the society building: four floors, a few windows warm
    im, d = _pil(W, H)
    bx0, bx1 = int(W * 0.14), int(W * 0.78)
    by0, by1 = int(H * 0.30), int(H * 1.02)
    d.rectangle([bx0, by0, bx1, by1], fill=_c("#c9b9a2"))
    d.rectangle([bx0, by0, bx1, by0 + int(H * 0.022)], fill=_c("#a99a85"))
    rng = np.random.default_rng(seed + 9)
    cols, rows = 6, 4
    for r_ in range(rows):
        fy = by0 + int(H * 0.055) + r_ * int(H * 0.165)
        d.rectangle([bx0, fy + int(H * 0.115), bx1, fy + int(H * 0.135)], fill=_c("#b5a692"))
        for c_ in range(cols):
            wx = bx0 + int((c_ + 0.5) * (bx1 - bx0) / cols) - int(W * 0.030)
            lit = rng.random() < 0.45
            d.rectangle([wx, fy, wx + int(W * 0.060), fy + int(H * 0.098)],
                        fill=_c("#f6cf8a") if lit else _c("#51607a"))
            d.rectangle([wx, fy, wx + int(W * 0.060), fy + int(H * 0.098)],
                        outline=_c("#8d8070"), width=2)
            d.line([wx + int(W * 0.030), fy, wx + int(W * 0.030), fy + int(H * 0.098)],
                   fill=_c("#8d8070"), width=2)
            if rng.random() < 0.3:      # railing
                d.rectangle([wx - int(W * 0.006), fy + int(H * 0.088), wx + int(W * 0.066), fy + int(H * 0.112)],
                            fill=_c("#8f8373"))
    # water tank on the roof
    d.rectangle([int(W * 0.54), by0 - int(H * 0.085), int(W * 0.66), by0], fill=_c("#8e9aa6"))
    d.rectangle([int(W * 0.545), by0 - int(H * 0.095), int(W * 0.655), by0 - int(H * 0.078)], fill=_c("#7c8794"))
    p.add(*_np(im), 1.0)

    # laundry line + wires, the thing that says "people live here"
    im, d = _pil(W, H)
    for k, yy in enumerate((0.47, 0.64)):
        y0 = int(H * yy)
        pts = [(int(W * 0.16) + i, int(y0 + 14 * np.sin(np.pi * i / (W * 0.60))))
               for i in range(0, int(W * 0.60), 6)]
        d.line(pts, fill=_c("#6d6457"), width=2)
        for j, col in enumerate(("#d9e3ea", "#e0b6a2", "#cfd6b4", "#e8d7a6", "#b9c6d6")):
            px = int(W * (0.20 + j * 0.10)) + k * int(W * 0.04)
            py = int(y0 + 14 * np.sin(np.pi * (px - W * 0.16) / (W * 0.60)))
            d.polygon([(px, py), (px + int(W * 0.045), py),
                       (px + int(W * 0.040), py + int(H * 0.075)), (px + int(W * 0.006), py + int(H * 0.070))],
                      fill=_c(col))
    p.add(*_np(im), 1.08)

    # foreground tree mass, out of focus
    im, d = _pil(W, H)
    rng = np.random.default_rng(seed + 21)
    for i in range(70):
        cxp = int(W * (0.86 + rng.normal(0, 0.07)))
        cyp = int(H * (0.30 + rng.normal(0, 0.22)))
        rr = int(W * rng.uniform(0.025, 0.065))
        d.ellipse([cxp - rr, cyp - rr, cxp + rr, cyp + rr], fill=_c("#2d3f33"))
    rgb, a = _np(im, soften=2.4)
    p.add(rgb, a, 1.35)
    return p


# ============================================================ 2. the meeting room


def meeting_room(W: int, H: int, *, seed: int = 31) -> Plate:
    p = Plate(W, H)
    im, d = _pil(W, H)
    d.rectangle([0, 0, W, H], fill=_c("#cdbda3"))                       # wall
    d.rectangle([0, int(H * 0.72), W, H], fill=_c("#8e7f6b"))           # dado
    d.rectangle([0, int(H * 0.715), W, int(H * 0.735)], fill=_c("#6f6253"))
    rgb, a = _np(im)
    rgb *= (1.0 + 0.10 * (g.fbm(H, W, octaves=4, base=6, seed=seed) - 0.5))[..., None]
    p.add(rgb, a, 1.0)

    im, d = _pil(W, H)
    # window, left, late afternoon
    wx0, wy0, wx1, wy1 = int(W * 0.04), int(H * 0.16), int(W * 0.30), int(H * 0.62)
    d.rectangle([wx0 - 8, wy0 - 8, wx1 + 8, wy1 + 8], fill=_c("#6e6150"))
    d.rectangle([wx0, wy0, wx1, wy1], fill=_c("#f6e0b4"))
    d.line([(wx0 + wx1) // 2, wy0, (wx0 + wx1) // 2, wy1], fill=_c("#6e6150"), width=6)
    d.line([wx0, (wy0 + wy1) // 2, wx1, (wy0 + wy1) // 2], fill=_c("#6e6150"), width=6)
    for i in range(5):                                                   # grille
        gx = wx0 + int((i + 1) * (wx1 - wx0) / 6)
        d.line([gx, wy0, gx, wy1], fill=_c("#8a7c69"), width=2)
    # notice board with the society's papers
    bx0, by0, bx1, by1 = int(W * 0.44), int(H * 0.18), int(W * 0.76), int(H * 0.50)
    d.rectangle([bx0 - 7, by0 - 7, bx1 + 7, by1 + 7], fill=_c("#7d6a52"))
    d.rectangle([bx0, by0, bx1, by1], fill=_c("#b9a383"))
    rng = np.random.default_rng(seed + 3)
    for i in range(7):
        px = bx0 + int(rng.uniform(0.04, 0.70) * (bx1 - bx0))
        py = by0 + int(rng.uniform(0.06, 0.66) * (by1 - by0))
        pw, ph = int(W * 0.075), int(H * 0.105)
        d.rectangle([px, py, px + pw, py + ph], fill=_c("#f1ebdd"))
        for ln in range(4):
            d.line([px + 6, py + 10 + ln * 10, px + pw - 8, py + 10 + ln * 10], fill=_c("#b9b2a4"), width=2)
    # calendar
    cx0, cy0 = int(W * 0.82), int(H * 0.20)
    d.rectangle([cx0, cy0, cx0 + int(W * 0.11), cy0 + int(H * 0.19)], fill=_c("#efe8d9"))
    d.rectangle([cx0, cy0, cx0 + int(W * 0.11), cy0 + int(H * 0.050)], fill=_c("#9e4a44"))
    # tube light
    d.rectangle([int(W * 0.34), int(H * 0.055), int(W * 0.66), int(H * 0.082)], fill=_c("#f3f6ea"))
    p.add(*_np(im), 1.0)

    # table, foreground
    im, d = _pil(W, H)
    d.polygon([(int(W * -0.05), int(H * 0.96)), (int(W * 0.12), int(H * 0.80)),
               (int(W * 0.88), int(H * 0.80)), (int(W * 1.05), int(H * 0.96)),
               (int(W * 1.05), H), (int(W * -0.05), H)], fill=_c("#7a5c43"))
    d.line([(int(W * 0.12), int(H * 0.805)), (int(W * 0.88), int(H * 0.805))], fill=_c("#99785a"), width=5)
    for i, px in enumerate((0.22, 0.46, 0.70)):                          # tea glasses + register
        gx = int(W * px)
        d.rectangle([gx, int(H * 0.845), gx + int(W * 0.028), int(H * 0.905)], fill=_c("#d8cfc0"))
        d.rectangle([gx, int(H * 0.862), gx + int(W * 0.028), int(H * 0.905)], fill=_c("#a9744a"))
    d.polygon([(int(W * 0.52), int(H * 0.86)), (int(W * 0.70), int(H * 0.84)),
               (int(W * 0.74), int(H * 0.90)), (int(W * 0.56), int(H * 0.93))], fill=_c("#e7decd"))
    d.polygon([(int(W * 0.52), int(H * 0.86)), (int(W * 0.615), int(H * 0.85)),
               (int(W * 0.655), int(H * 0.915)), (int(W * 0.56), int(H * 0.93))], fill=_c("#d9cfbb"))
    p.add(*_np(im), 1.22)
    return p


def ceiling_fan(W: int, H: int, angle: float, *, cx=0.5, cy=0.085, r=0.17) -> tuple[np.ndarray, np.ndarray]:
    im, d = _pil(W, H)
    px, py = cx * W, cy * H
    rr = r * W
    for i in range(3):
        th = np.deg2rad(angle + i * 120)
        tipx, tipy = px + np.cos(th) * rr, py + np.sin(th) * rr * 0.30
        nx, ny = -np.sin(th) * rr * 0.10, np.cos(th) * rr * 0.030
        d.polygon([(px + nx * 0.4, py + ny * 0.4), (tipx + nx, tipy + ny),
                   (tipx - nx, tipy - ny), (px - nx * 0.4, py - ny * 0.4)], fill=_c("#6c6457"))
    d.ellipse([px - rr * 0.11, py - rr * 0.045, px + rr * 0.11, py + rr * 0.045], fill=_c("#565046"))
    d.line([px, 0, px, py], fill=_c("#565046"), width=max(2, int(W * 0.006)))
    return _np(im, soften=1.1)


# ============================================================ 3. the builder's door


def builder_door(W: int, H: int, *, mood: str = "evening", seed: int = 41) -> Plate:
    """mood: evening | rain | night | monsoon — only the light changes, never the frame."""
    tone = {
        "evening": ("#c9b49a", "#8a7866", "#f5d59c", 0.95),
        "rain":    ("#9aa3a6", "#6b7476", "#cfd9dc", 0.62),
        "night":   ("#5a5a6b", "#3d3d4c", "#e8c184", 0.42),
        "monsoon": ("#8d948f", "#5e6562", "#c8d2c6", 0.55),
    }[mood]
    wall, dado, lamp, lift = tone
    p = Plate(W, H)
    im, d = _pil(W, H)
    d.rectangle([0, 0, W, H], fill=_c(wall))
    d.rectangle([0, int(H * 0.70), W, H], fill=_c(dado))
    d.rectangle([0, int(H * 0.695), W, int(H * 0.712)], fill=_c("#564a3d"))
    rgb, a = _np(im)
    rgb *= (1.0 + 0.12 * (g.fbm(H, W, octaves=4, base=5, seed=seed) - 0.5))[..., None]
    rgb *= lift
    p.add(rgb, a, 1.0)

    im, d = _pil(W, H)
    dx0, dy0, dx1, dy1 = int(W * 0.40), int(H * 0.22), int(W * 0.68), int(H * 0.95)
    d.rectangle([dx0 - 10, dy0 - 10, dx1 + 10, dy1], fill=_c("#5d4a39"))
    d.rectangle([dx0, dy0, dx1, dy1], fill=_c("#7c5f45"))
    for yy in (0.32, 0.58):                                                # panels
        d.rectangle([dx0 + int(W * 0.03), int(H * yy), dx1 - int(W * 0.03), int(H * (yy + 0.18))],
                    outline=_c("#5d4a39"), width=4)
    d.ellipse([dx1 - int(W * 0.055), int(H * 0.56), dx1 - int(W * 0.030), int(H * 0.585)], fill=_c("#c9a24a"))
    # nameplate
    px0, py0 = int(W * 0.415), int(H * 0.11)
    d.rectangle([px0, py0, px0 + int(W * 0.25), py0 + int(H * 0.075)], fill=_c("#b8973f"))
    d.rectangle([px0 + 4, py0 + 4, px0 + int(W * 0.25) - 4, py0 + int(H * 0.075) - 4],
                outline=_c("#7d6424"), width=3)
    # a plastic chair nobody sits on
    d.polygon([(int(W * 0.13), int(H * 0.72)), (int(W * 0.26), int(H * 0.72)),
               (int(W * 0.25), int(H * 0.86)), (int(W * 0.14), int(H * 0.86))], fill=_c("#8f9a7d"))
    d.polygon([(int(W * 0.14), int(H * 0.72)), (int(W * 0.25), int(H * 0.72)),
               (int(W * 0.245), int(H * 0.50)), (int(W * 0.155), int(H * 0.50))], fill=_c("#9fab8b"))
    rgb, a = _np(im)
    p.add(rgb * lift, a, 1.05)
    return p


def nameplate_text(W: int, H: int) -> tuple[np.ndarray, np.ndarray]:
    return g.text_layer(W, H, [
        {"text": "सेठ बिल्डर्स", "x": 0.54, "y": 0.133, "size": int(H * 0.040),
         "color": "#3a2d12", "bold": True, "shadow": False},
        {"text": "SETH BUILDERS", "x": 0.54, "y": 0.168, "size": int(H * 0.024),
         "color": "#4a3a18", "shadow": False},
    ])


# ============================================================ 4. the site in 2019


def site_2019(W: int, H: int, *, seed: int = 55) -> Plate:
    p = Plate(W, H)
    sky = g.paint_sky(H, W, [(0.0, "#2a5f91"), (0.42, "#8ec2dd"), (0.74, "#f4cf9b"), (1.0, "#fae3bd")],
                      seed=seed, sun=(0.80, 0.24), sun_strength=0.42)
    p.add(sky, None, 0.06)
    cr, ca = g.paint_clouds(H, W, seed=seed + 1,
                            clouds=[dict(x=0.28, y=0.34, w=0.44, h=0.11, puffs=12),
                                    dict(x=0.80, y=0.27, w=0.36, h=0.09, puffs=10)])
    p.add(cr, ca * 0.9, 0.12)

    im, d = _pil(W, H)                                     # tower under construction
    tx0, tx1 = int(W * 0.30), int(W * 0.62)
    d.rectangle([tx0, int(H * 0.12), tx1, int(H * 1.0)], fill=_c("#b3b0a6"))
    for i in range(9):
        y = int(H * 0.12) + i * int(H * 0.098)
        d.rectangle([tx0, y, tx1, y + 5], fill=_c("#8d8a81"))
    for i in range(10):                                    # scaffolding
        x = tx0 + i * (tx1 - tx0) // 9
        d.line([x, int(H * 0.12), x, H], fill=_c("#8a8578"), width=2)
    for i in (0, 2, 5):                                    # green safety netting, in strips
        x = tx0 + i * (tx1 - tx0) // 9
        d.rectangle([x, int(H * 0.30 + i * H * 0.04), x + (tx1 - tx0) // 9, int(H * 0.95)],
                    fill=_c("#88a87f"))
    p.add(*_np(im), 1.0)

    im, d = _pil(W, H)                                     # crane
    mx = int(W * 0.72)
    d.rectangle([mx - 6, int(H * 0.08), mx + 6, int(H * 1.0)], fill=_c("#d6a23c"))
    d.rectangle([int(W * 0.46), int(H * 0.075), int(W * 0.88), int(H * 0.092)], fill=_c("#d6a23c"))
    d.line([int(W * 0.52), int(H * 0.092), int(W * 0.52), int(H * 0.30)], fill=_c("#6f6a58"), width=2)
    d.rectangle([int(W * 0.505), int(H * 0.30), int(W * 0.535), int(H * 0.34)], fill=_c("#8b8578"))
    p.add(*_np(im), 0.80)
    return p


# ============================================================ 5. the pasture


def pasture(W: int, H: int, *, seed: int = 71) -> Plate:
    p = Plate(W, H)
    sky = g.paint_sky(H, W, [(0.0, "#2f6ba0"), (0.38, "#95c8e0"), (0.70, "#f6d49e"), (1.0, "#fbe7c4")],
                      seed=seed, sun=(0.24, 0.30), sun_strength=0.50)
    p.add(sky, None, 0.05)
    cr, ca = g.paint_clouds(H, W, seed=seed + 4,
                            clouds=[dict(x=0.30, y=0.36, w=0.50, h=0.13, puffs=14),
                                    dict(x=0.82, y=0.28, w=0.34, h=0.09, puffs=10)],
                            sun_dir=(-0.72, -0.70))
    p.add(cr, ca * 0.95, 0.10)

    far = g.brush_edge(g.hill_mask(H, W, top=0.62, humps=[(0.18, 0.30, 0.09), (0.76, 0.34, 0.12)], seed=seed + 7),
                       seed=seed + 7, amp=2.0, soft=1.6)
    p.add(g.flat_layer(far, "#8fae8a", "#6e9478", seed=seed + 7), far, 0.30)

    mid = g.brush_edge(g.hill_mask(H, W, top=0.74, humps=[(0.45, 0.42, 0.10)], seed=seed + 11),
                       seed=seed + 11, amp=2.2, soft=1.4)
    p.add(g.flat_layer(mid, "#6f9a62", "#4e7a4c", seed=seed + 11), mid, 0.58)

    near = g.brush_edge(g.hill_mask(H, W, top=0.86, humps=[(0.30, 0.50, 0.05)], seed=seed + 13),
                        seed=seed + 13, amp=2.4, soft=1.2)
    rgb = g.flat_layer(near, "#79a85f", "#55803f", seed=seed + 13)
    tuft = g.fbm(H, W, octaves=5, base=24, seed=seed + 17)
    rgb *= (0.90 + 0.22 * tuft)[..., None]
    p.add(np.clip(rgb, 0, 1), near, 1.0)

    im, d = _pil(W, H)                                     # a single tree, the Ghibli full stop
    tx, ty = int(W * 0.80), int(H * 0.80)
    d.polygon([(tx - 7, ty), (tx + 7, ty), (tx + 4, int(H * 0.56)), (tx - 4, int(H * 0.56))], fill=_c("#5b4733"))
    rng = np.random.default_rng(seed + 23)
    for i in range(46):
        cxp = tx + int(rng.normal(0, W * 0.035))
        cyp = int(H * 0.50) + int(rng.normal(0, H * 0.045))
        rr = int(W * rng.uniform(0.022, 0.048))
        d.ellipse([cxp - rr, cyp - rr, cxp + rr, cyp + rr], fill=_c("#3f6b40"))
    p.add(*_np(im, soften=1.0), 1.0)
    return p
