"""
styles.py — pluggable looks for the same film.

The edit, the blocking and the soundtrack never change: a style only decides
how a figure is filled and how the finished frame is treated. That is why
switching costs nothing — no new voice takes, no re-timing, no re-cutting.

Each Style supplies:
    char(rgb, a)    how a figure or animal is filled before compositing
    frame(img, t)   the whole look of the finished frame
    sub_*           subtitle colours, since a light style needs dark type
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
import numpy as np
import cv2

import ghibli as g

LUM = np.float32([0.299, 0.587, 0.114])


def lum(img):
    return img @ LUM


def tint(x, color: str):
    """Map a 0..1 scalar field onto a two-colour ramp ending at `color`."""
    return x[..., None] * g.hex_rgb(color)[None, None, :]


def edges(img, *, scale=1.0, thresh=0.06):
    l = g.blur(lum(img), 1.0)
    gx = cv2.Sobel(l, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(l, cv2.CV_32F, 0, 1, ksize=3)
    e = np.sqrt(gx * gx + gy * gy) * scale
    return np.clip((e - thresh) / 0.28, 0, 1)


def posterize(x, levels: int):
    return np.round(x * (levels - 1)) / (levels - 1)


def weave(img, t, amp=1.2, seed=0):
    """Gate weave: the tiny drift of film through a projector."""
    h, w = img.shape[:2]
    dx = amp * np.sin(t * 7.3 + seed) + amp * 0.6 * np.sin(t * 2.1)
    dy = amp * 0.7 * np.sin(t * 5.1 + 1.7 + seed)
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)


def speckle(img, t, *, n=26, seed=0, dark=True):
    h, w = img.shape[:2]
    rng = np.random.default_rng(int(t * 24) * 7919 + seed)
    out = img.copy()
    for _ in range(n):
        x, y = int(rng.uniform(0, w)), int(rng.uniform(0, h))
        r = int(rng.uniform(1, 2.6))
        cv2.circle(out, (x, y), r, (0.07, 0.06, 0.05) if dark else (0.95, 0.93, 0.86), -1)
    if rng.random() < 0.16:                       # an occasional scratch
        x = int(rng.uniform(0, w))
        cv2.line(out, (x, 0), (x + int(rng.uniform(-6, 6)), h),
                 (0.9, 0.88, 0.8) if dark else (0.2, 0.2, 0.2), 1)
    return out


@dataclass
class Style:
    key: str
    name: str
    char: Callable
    frame: Callable
    sub_fg: str = "#fff3dc"
    sub_name_col: str = "#cbb68f"
    sub_hi: str = "#ffe2ab"
    sub_dark_band: bool = True


# ============================================================ A. painted (the original)


def _painted_char(rgb, a):
    return rgb


def _painted_frame(img, t):
    img = g.bloom(img, thresh=0.80, sigma=15, strength=0.26)
    img = g.paper(img, strength=0.040)
    img = g.grade(img, amount=0.20)
    return g.vignette(img, strength=0.24)


# ============================================================ B. shadow theatre


def _shadow_char(rgb, a):
    return np.zeros_like(rgb) + np.float32([0.055, 0.042, 0.038])


def _shadow_frame(img, t):
    h, w = img.shape[:2]
    l = lum(img)
    # Normalise per frame: a sunlit exterior and a dim room must both resolve
    # into screen-and-ink, so the cut is made relative to this frame's own range.
    lo, hi = np.percentile(l, 12), np.percentile(l, 96)
    ln = np.clip((l - lo) / max(hi - lo, 1e-3), 0, 1)
    ink = 1.0 - g.smoothstep(0.42, 0.70, ln)
    ink = np.maximum(ink, edges(img, scale=2.0, thresh=0.05) * 0.85)   # keep shapes in bright scenes
    ink = g.blur(ink, 0.9)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    lamp = np.exp(-((((xx / w) - 0.5) * 1.15) ** 2 + (((yy / h) - 0.40) * 1.45) ** 2) / 0.30)
    screen = (g.hex_rgb("#6d4420")[None, None, :] * 0.35
              + g.hex_rgb("#ffd79a")[None, None, :] * lamp[..., None] * 0.95)
    cloth = (g.fbm(h, w, octaves=2, base=max(60, w // 8), seed=4) - 0.5)
    cloth += 0.5 * (np.sin(yy * 2.2) * 0.5 + np.sin(xx * 2.2) * 0.5) * 0.06
    screen *= (1.0 + 0.10 * cloth)[..., None]
    out = screen * (1 - ink[..., None]) + g.hex_rgb("#140d0a")[None, None, :] * ink[..., None]
    out = g.bloom(out, thresh=0.62, sigma=22, strength=0.38)
    out = g.vignette(out, strength=0.52, radius=0.88)
    return np.clip(out, 0, 1)


# ============================================================ C. woodcut / linocut


def _woodcut_char(rgb, a):
    return posterize(np.clip(rgb * 1.08, 0, 1), 3)


def _woodcut_frame(img, t):
    h, w = img.shape[:2]
    l = lum(img)
    tone = posterize(g.smoothstep(0.10, 0.86, l), 3)          # three blocks of tone
    paper = g.hex_rgb("#efe3c8")[None, None, :]
    ink = g.hex_rgb("#1d1a18")[None, None, :]
    spot = g.hex_rgb("#9c3a2c")[None, None, :]
    out = ink * (1 - tone[..., None]) + paper * tone[..., None]
    # a second plate in one spot colour, printed slightly out of register
    sat = np.max(img, axis=2) - np.min(img, axis=2)
    mid = (((tone > 0.3) & (tone < 0.8)) & (sat < 0.22)).astype(np.float32)
    mid = cv2.warpAffine(mid, np.float32([[1, 0, 1.6], [0, 1, -1.2]]), (w, h))
    out = out * (1 - mid[..., None] * 0.55) + spot * mid[..., None] * 0.55
    e = edges(img, scale=2.3, thresh=0.05)
    out = out * (1 - e[..., None] * 0.92)                      # cut lines
    grainy = g.fbm(h, w, octaves=3, base=max(30, w // 16), seed=9) - 0.5
    out = np.clip(out * (1 + 0.14 * grainy)[..., None], 0, 1)
    return g.vignette(out, strength=0.16)


# ============================================================ D. ink wash (स्याही)


def _ink_char(rgb, a):
    l = lum(rgb)[..., None]
    return np.clip(l * 0.78 + 0.10, 0, 1) * np.float32([1.0, 0.98, 0.94])


def _ink_frame(img, t):
    h, w = img.shape[:2]
    l = lum(img)
    lo, hi = np.percentile(l, 8), np.percentile(l, 97)
    ln = np.clip((l - lo) / max(hi - lo, 1e-3), 0, 1)
    wash = (1.0 - g.smoothstep(0.16, 0.90, ln)) ** 0.78        # ink density
    wash = np.clip(wash * 1.25, 0, 1)
    wash = g.blur(wash, 1.3)
    bleed = g.fbm(h, w, octaves=4, base=max(8, w // 70), seed=15) - 0.5
    wash = np.clip(wash * (1 + 0.45 * bleed), 0, 1)
    paper = g.hex_rgb("#f2ead6")[None, None, :]
    ink = g.hex_rgb("#17130f")[None, None, :]
    out = paper * (1 - wash[..., None]) + ink * wash[..., None]
    e = edges(img, scale=2.2, thresh=0.06)
    e = g.blur(e, 1.0)
    out = out * (1 - e[..., None] * 0.80)                      # a darker brush edge
    tooth = g.fbm(h, w, octaves=3, base=max(24, w // 22), seed=21) - 0.5
    out = np.clip(out * (1 + 0.11 * tooth)[..., None], 0, 1)
    return g.vignette(out, strength=0.18)


# ============================================================ E. archival 16mm sepia


def _sepia_char(rgb, a):
    return rgb


def _sepia_frame(img, t):
    h, w = img.shape[:2]
    l = g.blur(lum(img), 0.7)
    l = np.clip((l - 0.5) * 1.22 + 0.5, 0, 1)
    ramp = (g.hex_rgb("#1d140c")[None, None, :] * (1 - l[..., None]) ** 1.15
            + g.hex_rgb("#f6e3bd")[None, None, :] * l[..., None] ** 0.92)
    flicker = 1.0 + 0.055 * np.sin(t * 41.0) + 0.030 * np.sin(t * 17.3 + 1.1)
    out = np.clip(ramp * flicker, 0, 1)
    out = weave(out, t, amp=1.1)
    out = speckle(out, t, n=22)
    rng = np.random.default_rng(int(t * 1000) % 7919)
    gr = cv2.resize(rng.standard_normal((h // 2, w // 2)).astype(np.float32), (w, h))
    out = np.clip(out + gr[..., None] * 0.030, 0, 1)
    out = g.bloom(out, thresh=0.74, sigma=13, strength=0.22)
    return g.vignette(out, strength=0.44, radius=0.90)


# ============================================================ F. blueprint


def _blue_char(rgb, a):
    return np.zeros_like(rgb) + 0.62


def _blue_frame(img, t):
    h, w = img.shape[:2]
    paper = g.hex_rgb("#12355e")[None, None, :]
    line = g.hex_rgb("#dbe8f5")[None, None, :]
    out = np.repeat(np.repeat(paper, h, 0), w, 1).copy()
    yy, xx = np.mgrid[0:h, 0:w]
    grid = (((xx % 32) < 1) | ((yy % 32) < 1)).astype(np.float32) * 0.16
    grid += (((xx % 160) < 1) | ((yy % 160) < 1)).astype(np.float32) * 0.20
    out = np.clip(out + grid[..., None] * line, 0, 1)
    fill = g.smoothstep(0.18, 0.95, lum(img)) * 0.16           # faint tonal wash
    out = np.clip(out + fill[..., None] * line, 0, 1)
    e = edges(img, scale=3.0, thresh=0.035)
    e = np.clip(e + edges(img, scale=1.4, thresh=0.015) * 0.35, 0, 1)
    out = out * (1 - e[..., None]) + line * e[..., None]
    tooth = g.fbm(h, w, octaves=3, base=max(20, w // 26), seed=33) - 0.5
    out = np.clip(out * (1 + 0.08 * tooth)[..., None], 0, 1)
    return g.vignette(out, strength=0.28)


STYLES = {
    "painted": Style("painted", "पेंटेड 2.5D (Ghibli-अंदाज़)", _painted_char, _painted_frame),
    "shadow": Style("shadow", "छाया-नाटक / कठपुतली", _shadow_char, _shadow_frame,
                    sub_fg="#ffe8c0", sub_name_col="#c9a173", sub_hi="#ffd79a"),
    "woodcut": Style("woodcut", "वुडकट / लिनोकट", _woodcut_char, _woodcut_frame,
                     sub_fg="#1d1a18", sub_name_col="#6b4036", sub_hi="#8c2f22",
                     sub_dark_band=False),
    "ink": Style("ink", "स्याही-रंग (ink wash)", _ink_char, _ink_frame,
                 sub_fg="#201c1a", sub_name_col="#6b635c", sub_hi="#3b332e",
                 sub_dark_band=False),
    "sepia": Style("sepia", "आर्काइवल सीपिया (16mm)", _sepia_char, _sepia_frame,
                   sub_fg="#f6e6c2", sub_name_col="#c2a07d",
                   sub_hi="#ffe0a4"),
    "blueprint": Style("blueprint", "ब्लूप्रिंट", _blue_char, _blue_frame,
                       sub_fg="#e6f0fa", sub_name_col="#9bb6d2", sub_hi="#bcd8f2"),
}
