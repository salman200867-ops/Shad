"""
characters.py — parametric painted figures for the parable reel.

Drawn with Pillow at 3x and downsampled, then cel-shaded: flat fill, one hard
shadow tone, a thin warm rim on the lit side, and a soft dark line around the
silhouette. Faces follow the economy of hand-drawn animation — an almond eye
under a heavy lash line, a dark iris with one catchlight, a wedge for the nose.
Anything more detailed reads as a doll at 480p.

Framing is explicit, because proportion is what makes or breaks a stylised
figure: "bust" (head and shoulders), "half" (to the waist), "full".
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import cv2
from PIL import Image, ImageDraw

import ghibli as g

SS = 3

FRAMES = {           # head half-height as a fraction of box height, and head centre y
    "bust": (0.230, 0.335),
    "half": (0.140, 0.225),
    "full": (0.082, 0.135),
}


@dataclass
class Person:
    name: str
    skin: str = "#d7a67c"
    skin_sh: str = "#b4805a"
    hair: str = "#2a2320"
    hair_hi: str = "#4a3d33"
    cloth: str = "#5d7f9e"
    cloth_sh: str = "#425c74"
    hair_style: str = "short"      # short | bald_side | bun | cap | swept | curly
    build: float = 1.0
    head: float = 1.0              # head size multiplier
    glasses: bool = False
    moustache: str = ""            # thin | thick | white
    stubble: bool = False
    bindi: bool = False
    dupatta: str = ""
    collar: str = "round"          # round | v | kurta
    brow: float = 0.0


@dataclass
class Rig:
    blink: float = 0.0
    jaw: float = 0.0
    turn: float = 0.0
    tilt: float = 0.0
    lean: float = 0.0
    breathe: float = 0.0
    brow: float = 0.0
    mouth: str = "neutral"         # neutral | smile | flat | frown
    eyes: str = "open"             # open | down | side | closed


def _c(s: str, a: int = 255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def _mix(c1: str, c2: str, t: float):
    a, b = np.array(_c(c1)[:3], float), np.array(_c(c2)[:3], float)
    m = a * (1 - t) + b * t
    return (int(m[0]), int(m[1]), int(m[2]), 255)


def _ell(d, cx, cy, rx, ry, fill, outline=None, wid=0):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill, outline=outline, width=wid)


def _shade(rgb, a, *, light=(0.72, -0.70), strength=0.30, rim=0.30, line=0.42):
    h, w = a.shape
    inside = g.blur(a, max(h, w) * 0.020)
    nx = cv2.Sobel(inside, cv2.CV_32F, 1, 0, ksize=5)
    ny = cv2.Sobel(inside, cv2.CV_32F, 0, 1, ksize=5)
    mag = np.sqrt(nx * nx + ny * ny) + 1e-6
    ld = np.array(light, np.float32); ld /= np.linalg.norm(ld)
    lam = -(nx * ld[0] + ny * ld[1]) / mag
    sh = (1 - g.smoothstep(-0.26, 0.04, lam)) * a * strength
    rgb = rgb * (1 - sh[..., None]) + rgb * np.float32([0.60, 0.64, 0.82]) * sh[..., None]
    edge = np.clip(a * (1 - g.blur(a, max(h, w) * 0.009)) * 3.2, 0, 1)
    rgb = np.clip(rgb + (edge * np.clip(lam, 0, 1) * rim)[..., None] * np.float32([0.42, 0.33, 0.16]), 0, 1)
    if line > 0:   # soft contour, a dark tint of the fill rather than black
        ring = np.clip(g.blur(a, 1.0) - g.blur(a, 2.2), 0, 1) * line * 3.0
        rgb = np.clip(rgb * (1 - np.clip(ring, 0, 1)[..., None] * 0.55), 0, 1)
    return rgb


# ----------------------------------------------------------------------------- face


def _eye(d, p, r, ex, ey, ew, eh, S, squash=1.0):
    """Almond eye: two arcs, with the iris clipped to the lid opening."""
    dark = _c("#2e2420")
    ew *= max(squash, 0.12)
    if r.eyes == "closed" or r.blink > 0.78:
        d.arc([ex - ew, ey - eh * 0.7, ex + ew, ey + eh * 0.7], 200, 340, fill=dark, width=int(S * 1.7))
        return
    k = 1.0 - r.blink * 0.86
    up, dn = eh * 1.00 * k, eh * 0.80 * k
    t = np.linspace(0.0, 1.0, 26)
    top = [(ex - ew + 2 * ew * u, ey - up * float(np.sin(np.pi * u) ** 0.85)) for u in t]
    bot = [(ex + ew - 2 * ew * u, ey + dn * float(np.sin(np.pi * u) ** 0.85)) for u in t]
    poly = top + bot

    pad = int(max(ew, eh) * 2 + 6)
    x0, y0 = int(ex - pad), int(ey - pad)
    tile = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    shifted = [(px - x0, py - y0) for px, py in poly]
    td.polygon(shifted, fill=_c("#fbf7f0"))
    ix = ex + (0.26 * ew if r.eyes == "side" else 0.0) - x0
    iy = ey + (dn * 0.26 if r.eyes == "down" else 0.0) - y0
    ir = min(ew * 0.80, up * 1.02)
    td.ellipse([ix - ir, iy - ir * 1.05, ix + ir, iy + ir * 1.05], fill=_c("#3b2c25"))
    td.ellipse([ix - ir * 0.55, iy - ir * 0.52, ix + ir * 0.55, iy + ir * 0.58], fill=_c("#1b1411"))
    td.ellipse([ix - ir * 0.72, iy - ir * 0.78, ix - ir * 0.22, iy - ir * 0.30], fill=_c("#ffffff", 238))

    mask = Image.new("L", (pad * 2, pad * 2), 0)
    ImageDraw.Draw(mask).polygon(shifted, fill=255)
    tile.putalpha(Image.composite(tile.getchannel("A"), Image.new("L", mask.size, 0), mask))
    d._image.alpha_composite(tile, (x0, y0))

    d.line(top, fill=dark, width=int(S * 1.9), joint="curve")      # lash line
    d.line(bot[:len(bot) // 2], fill=_mix(p.skin_sh, "#000000", 0.25), width=int(S * 0.9), joint="curve")


def _draw_face(d, p: Person, r: Rig, cx, cy, hx, hy, S):
    """hx, hy = head half-width / half-height."""
    turn = r.turn
    ox = turn * hx * 0.22
    skin = _c(p.skin)

    for sgn in (-1, 1):                                          # ears
        if turn * sgn > -0.5:
            _ell(d, cx + sgn * hx * 0.97 + ox * 0.5, cy + hy * 0.10, hx * 0.13, hy * 0.17, skin)
    _ell(d, cx + ox * 0.35, cy, hx * (1 - abs(turn) * 0.08), hy, skin)          # cranium
    d.chord([cx - hx * 0.84 + ox * 0.5, cy - hy * 0.25, cx + hx * 0.84 + ox * 0.5, cy + hy * 1.12],
            0, 180, fill=skin)                                                  # jaw

    if p.hair_style not in ("bald_side",):      # hair casts on the brow
        d.chord([cx - hx * 1.00 + ox * 0.4, cy - hy * 0.98, cx + hx * 1.00 + ox * 0.4, cy - hy * 0.06],
                0, 180, fill=_mix(p.skin, p.skin_sh, 0.55))

    ey = cy + hy * 0.16
    ew, eh = hx * 0.26, hy * 0.145
    for sgn in (-1, 1):
        ex = cx + sgn * hx * 0.40 + ox
        if turn * sgn < -0.6:
            continue
        _eye(d, p, r, ex, ey, ew, eh, S, squash=1 - (0.34 if turn * sgn < 0 else 0) * abs(turn))

    bl = r.brow + p.brow                                                        # brows
    for sgn in (-1, 1):
        ex = cx + sgn * hx * 0.40 + ox
        if turn * sgn < -0.6:
            continue
        by = ey - hy * (0.30 + 0.055 * bl)
        d.arc([ex - ew * 1.15, by - hy * 0.11, ex + ew * 1.15, by + hy * 0.13],
              188 + (10 * bl if sgn < 0 else 0), 352 - (10 * bl if sgn > 0 else 0),
              fill=_mix(p.hair, "#000000", 0.1), width=int(S * 1.9))
    if p.glasses:
        for sgn in (-1, 1):
            ex = cx + sgn * hx * 0.40 + ox
            d.ellipse([ex - ew * 1.5, ey - eh * 1.9, ex + ew * 1.5, ey + eh * 1.9],
                      outline=_c("#4b423c", 230), width=int(S * 1.1))
        d.line([cx - hx * 0.14 + ox, ey, cx + hx * 0.14 + ox, ey], fill=_c("#4b423c", 230), width=int(S))

    nx0 = cx + ox * 1.3 + turn * hx * 0.06                                      # nose
    d.line([nx0 - hx * 0.02, cy + hy * 0.33, nx0 + (hx * 0.10 if turn >= 0 else -hx * 0.10), cy + hy * 0.48],
           fill=_mix(p.skin_sh, "#000000", 0.18), width=int(S * 1.9))

    my = cy + hy * 0.66                                                         # mouth
    mw = hx * 0.20
    if r.jaw > 0.05:
        _ell(d, nx0, my + hy * 0.03 * r.jaw, mw * (0.52 + 0.26 * r.jaw), hy * 0.095 * r.jaw, _c("#71403a"))
    elif r.mouth == "smile":
        d.arc([nx0 - mw, my - hy * 0.14, nx0 + mw, my + hy * 0.14], 15, 165, fill=_c("#7d4a40"), width=int(S * 1.6))
    elif r.mouth == "frown":
        d.arc([nx0 - mw, my + hy * 0.02, nx0 + mw, my + hy * 0.26], 196, 344, fill=_c("#7d4a40"), width=int(S * 1.6))
    else:
        d.line([nx0 - mw * 0.66, my, nx0 + mw * 0.66, my], fill=_c("#7d4a40"), width=int(S * 1.5))

    if p.stubble:   # opaque tint: ImageDraw overwrites alpha, it does not blend
        d.chord([cx - hx * 0.78 + ox * 0.5, cy + hy * 0.10, cx + hx * 0.78 + ox * 0.5, cy + hy * 1.16],
                0, 180, fill=_mix(p.skin, "#4a3c33", 0.26))
    if p.moustache:
        mc = _c("#efece7") if p.moustache == "white" else _mix(p.hair, "#000000", 0.05)
        th = hy * (0.045 if p.moustache == "thick" else 0.026)
        d.rounded_rectangle([nx0 - mw * 0.92, my - hy * 0.21 - th, nx0 + mw * 0.92, my - hy * 0.21 + th],
                            radius=th, fill=mc)
    if p.bindi:
        _ell(d, cx + ox * 1.15, cy - hy * 0.42, hx * 0.055, hx * 0.055, _c("#a32d35"))


def _draw_hair(d, p: Person, r: Rig, cx, cy, hx, hy, S, back=False):
    hc, hi = _c(p.hair), _c(p.hair_hi)
    ox = r.turn * hx * 0.22
    x, st = cx + ox * 0.4, p.hair_style
    if back:
        if st == "bald_side":
            return
        rx, ry = hx * (1.16 if st in ("bun", "curly") else 1.06), hy * 1.10
        _ell(d, x, cy + hy * 0.02, rx, ry, hc)
        if st == "bun":
            _ell(d, x + hx * 1.02, cy - hy * 0.42, hx * 0.36, hx * 0.36, hc)
        return
    if st == "bald_side":
        for sgn in (-1, 1):      # a horseshoe of grey, behind the ears only
            _ell(d, x + sgn * hx * 1.00, cy + hy * 0.06, hx * 0.22, hy * 0.34, _c("#cfcac2"))
        d.chord([x - hx * 1.06, cy - hy * 0.74, x + hx * 1.06, cy + hy * 0.26], 180, 360, fill=_c("#cfcac2"))
        _ell(d, x, cy - hy * 0.58, hx * 1.00, hy * 0.70, _c(p.skin))
        return
    if st == "cap":
        d.chord([x - hx * 1.10, cy - hy * 1.42, x + hx * 1.10, cy + hy * 0.34], 180, 360, fill=_c("#eae7e1"))
        d.rounded_rectangle([x - hx * 1.14, cy - hy * 0.50, x + hx * 1.14, cy - hy * 0.30],
                            radius=hy * 0.09, fill=_c("#e0dcd4"))
        return
    cap_top = cy - hy * (1.30 if st != "curly" else 1.40)
    d.chord([x - hx * 1.08, cap_top, x + hx * 1.08, cy + hy * 0.30], 180, 360, fill=hc)
    if st == "short":
        d.polygon([(x - hx * 1.04, cy - hy * 0.22), (x - hx * 0.88, cy - hy * 0.88),
                   (x - hx * 0.18, cy - hy * 1.18), (x - hx * 0.36, cy - hy * 0.30)], fill=hc)
    elif st == "swept":
        d.polygon([(x - hx * 1.06, cy - hy * 0.46), (x + hx * 0.20, cy - hy * 1.26),
                   (x + hx * 1.06, cy - hy * 0.70), (x + hx * 0.98, cy - hy * 0.22)], fill=hc)
    elif st == "bun":
        d.chord([x - hx * 1.04, cy - hy * 1.24, x + hx * 1.04, cy + hy * 0.16], 180, 360, fill=hc)
        d.arc([x - hx * 0.92, cy - hy * 1.16, x + hx * 0.92, cy - hy * 0.10], 200, 340, fill=hi, width=int(S * 1.4))
    elif st == "curly":
        for i in range(9):
            th = np.pi + np.pi * (i / 8.0)
            _ell(d, x + np.cos(th) * hx * 0.96, cy + np.sin(th) * hy * 0.92 - hy * 0.08,
                 hx * 0.24, hx * 0.24, hc)
    if st != "curly":
        d.arc([x - hx * 0.92, cy - hy * 1.20, x + hx * 0.58, cy - hy * 0.06], 196, 300,
              fill=hi, width=int(S * 1.7))


# ----------------------------------------------------------------------------- figure


def draw_person(p: Person, r: Rig, w: int, h: int, *, frame: str = "bust",
                arms: str = "rest") -> tuple[np.ndarray, np.ndarray]:
    S = SS
    W, H = w * S, h * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    fh, fy = FRAMES.get(frame, FRAMES["bust"])
    hy = H * fh * p.head
    hx = hy * 0.775
    cx = W * 0.5
    cy = H * fy + H * np.sin(r.breathe * 2 * np.pi) * 0.004
    sh_y = cy + hy * 1.50
    half = hx * (1.95 * p.build)

    cloth, cloth_sh = _c(p.cloth), _c(p.cloth_sh)
    _draw_hair(d, p, r, cx, cy, hx, hy, S, back=True)
    d.rounded_rectangle([cx - hx * 0.30, cy + hy * 0.62, cx + hx * 0.30, sh_y + hy * 0.10],
                        radius=hx * 0.16, fill=_mix(p.skin, "#000000", 0.18))      # neck in shadow

    pts = []
    n = 26
    for i in range(n + 1):                       # one smooth shoulder line, both sides
        u = i / n
        x = cx - half + 2 * half * u
        slope = abs(u - 0.5) * 2.0               # 0 at the neck, 1 at the arm
        y = sh_y - hy * 0.34 + hy * 0.80 * (slope ** 1.7)
        pts.append((x, y))
    d.polygon(pts + [(cx + half * 1.04, H), (cx - half * 1.04, H)], fill=cloth)

    if p.collar == "kurta":
        d.line([cx, sh_y - hy * 0.26, cx, sh_y + hy * 0.75], fill=cloth_sh, width=int(S * 1.7))
        d.arc([cx - hx * 0.50, sh_y - hy * 0.62, cx + hx * 0.50, sh_y + hy * 0.26], 0, 180,
              fill=cloth_sh, width=int(S * 2.1))
    elif p.collar == "v":
        d.polygon([(cx - hx * 0.46, sh_y - hy * 0.28), (cx, sh_y + hy * 0.44), (cx + hx * 0.46, sh_y - hy * 0.28)],
                  fill=cloth_sh)
    else:
        d.arc([cx - hx * 0.52, sh_y - hy * 0.52, cx + hx * 0.52, sh_y + hy * 0.30], 0, 180,
              fill=cloth_sh, width=int(S * 2.0))

    if arms == "fold" and frame != "bust":
        d.line([cx - half * 0.86, sh_y + hy * 0.9, cx + half * 0.30, sh_y + hy * 1.7],
               fill=cloth_sh, width=int(hx * 0.52))
        d.line([cx + half * 0.86, sh_y + hy * 0.9, cx - half * 0.30, sh_y + hy * 1.8],
               fill=cloth_sh, width=int(hx * 0.52))
    if p.dupatta:
        d.polygon([(cx - half * 0.98, sh_y + hy * 0.05), (cx + half * 0.40, sh_y + hy * 0.70),
                   (cx + half * 0.92, H), (cx - half * 0.30, H)], fill=_c(p.dupatta))

    _draw_face(d, p, r, cx, cy, hx, hy, S)
    _draw_hair(d, p, r, cx, cy, hx, hy, S, back=False)

    if abs(r.tilt) > 0.2 or abs(r.lean) > 0.2:
        M = cv2.getRotationMatrix2D((float(cx), float(sh_y)), float(r.tilt + r.lean), 1.0)
        im = Image.fromarray(cv2.warpAffine(np.array(im), M, (W, H), flags=cv2.INTER_LINEAR,
                                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)))

    arr = np.asarray(im, np.float32) / 255.0
    rgb = cv2.resize(arr[..., :3], (w, h), interpolation=cv2.INTER_AREA)
    a = g.blur(cv2.resize(arr[..., 3], (w, h), interpolation=cv2.INTER_AREA), 0.55)
    return _shade(rgb, a), a


# ----------------------------------------------------------------------------- cow


def draw_cow(w: int, h: int, *, calf: bool = False, body="#f4ece0", patch="#6b5a4c",
             tilt: float = 0.0, head_dip: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """A side-on cow, built from overlapping masses rather than a stick figure,
    so the silhouette stays whole when it is cel-shaded."""
    S = SS
    W, H = w * S, h * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bc, pc = _c(body), _c(patch)
    dk = _mix(body, "#241d17", 0.30)

    def E(cx, cy, rx, ry, fill):
        d.ellipse([cx * W - rx * W, cy * H - ry * H, cx * W + rx * W, cy * H + ry * H], fill=fill)

    young = 1.0 if not calf else 0.0
    hood = 0.10 * head_dip                       # how far the head is lowered
    leg_top, leg_bot = 0.54, 0.90 - (0.05 if calf else 0.0)
    lw = W * (0.016 if not calf else 0.020)

    for x, back in ((0.345, True), (0.435, False), (0.675, True), (0.765, False)):
        col = _mix(body, "#241d17", 0.30 if back else 0.06)
        d.rounded_rectangle([x * W - lw, leg_top * H, x * W + lw, leg_bot * H], radius=lw, fill=col)
        d.rounded_rectangle([x * W - lw * 1.2, leg_bot * H - h * S * 0.028,
                             x * W + lw * 1.2, leg_bot * H], radius=lw * 0.7,
                            fill=_mix(body, "#2a2119", 0.62))

    d.line([0.800 * W, 0.34 * H, 0.838 * W, 0.615 * H], fill=dk, width=int(S * 1.6))
    E(0.840, 0.640, 0.014, 0.028, pc)                                   # tail tuft

    E(0.56, 0.455, 0.255, 0.150, bc)                                    # barrel
    E(0.755, 0.430, 0.135, 0.150, bc)                                   # rump
    E(0.395, 0.455, 0.145, 0.150, bc)                                   # chest

    hx, hy = 0.175, 0.235 + hood                                        # head
    d.polygon([(0.335 * W, 0.345 * H), (0.455 * W, 0.395 * H),
               (0.300 * W, (hy + 0.115) * H), (0.205 * W, (hy + 0.055) * H),
               (0.225 * W, (hy - 0.045) * H)], fill=bc)                 # neck
    E(0.300, 0.350 + hood * 0.5, 0.085, 0.100, bc)                      # throat join
    E(hx, hy, 0.082 - 0.006 * young, 0.098, bc)
    E(hx - 0.052, hy + 0.062, 0.050, 0.052, _c("#dcb6a6"))              # muzzle
    E(hx - 0.068, hy + 0.045, 0.011, 0.012, _c("#b0857a"))              # nostril
    E(hx + 0.035, hy + 0.078, 0.034, 0.022, bc)                         # jaw
    E(hx + 0.012, hy - 0.020, 0.018, 0.024, _c("#2c231d"))              # eye
    E(hx + 0.006, hy - 0.030, 0.007, 0.009, _c("#ffffff", 225))
    for sgn in (-1, 1):                                                 # ears
        E(hx + 0.072, hy - 0.052 * sgn - 0.010, 0.040, 0.021, bc)
    if not calf:
        for sgn in (-1, 1):
            d.line([(hx + 0.026) * W, (hy - 0.078) * H,
                    (hx + 0.014 + 0.030 * sgn) * W, (hy - 0.128) * H],
                   fill=_c("#cdbfa6"), width=int(S * 3.0))
    E(0.545, 0.400, 0.085, 0.085, pc)                                   # markings
    E(0.700, 0.490, 0.062, 0.058, pc)
    E(0.430, 0.520, 0.045, 0.040, pc)

    if tilt:
        M = cv2.getRotationMatrix2D((W * 0.5, H * 0.5), float(tilt), 1.0)
        im = Image.fromarray(cv2.warpAffine(np.array(im), M, (W, H), flags=cv2.INTER_LINEAR,
                                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)))
    arr = np.asarray(im, np.float32) / 255.0
    rgb = cv2.resize(arr[..., :3], (w, h), interpolation=cv2.INTER_AREA)
    a = g.blur(cv2.resize(arr[..., 3], (w, h), interpolation=cv2.INTER_AREA), 0.55)
    return _shade(rgb, a, strength=0.24, rim=0.26), a


CAST = {
    "nasir":    Person("नसीर", skin="#c98f63", skin_sh="#a87049", hair="#241d1a", hair_hi="#453833",
                       cloth="#6d8aa6", cloth_sh="#4a657f", hair_style="short", stubble=True,
                       build=1.00, collar="round"),
    "joshi":    Person("जोशी काका", skin="#dcb089", skin_sh="#b78a66", hair="#cfcac2", hair_hi="#e7e3dc",
                       cloth="#f1ece1", cloth_sh="#d4cbba", hair_style="bald_side", glasses=True,
                       moustache="white", head=0.96, build=0.96, collar="kurta", brow=-0.2),
    "chairman": Person("चेयरमैन", skin="#c08a60", skin_sh="#9d6a45", hair="#3a302a", hair_hi="#584a41",
                       cloth="#bda777", cloth_sh="#96815a", hair_style="swept", moustache="thick",
                       build=1.18, head=1.02),
    "suman":    Person("सुमन ताई", skin="#d2a079", skin_sh="#ae7d57", hair="#2b2320", hair_hi="#473a34",
                       cloth="#9a5a6e", cloth_sh="#7a4356", hair_style="bun", bindi=True,
                       dupatta="#c3788c", build=0.92, head=0.98),
    "young":    Person("नया सदस्य", skin="#caa07b", skin_sh="#a67a56", hair="#1f1a18", hair_hi="#3d342f",
                       cloth="#5f6f63", cloth_sh="#44534a", hair_style="curly", build=0.98, head=1.0),
    "seth":     Person("सेठ", skin="#cfa173", skin_sh="#a97a4e", hair="#2e2622", hair_hi="#4d4139",
                       cloth="#f4f1ea", cloth_sh="#d3cec1", hair_style="swept", moustache="thick",
                       build=1.24, head=1.02, collar="v"),
}
