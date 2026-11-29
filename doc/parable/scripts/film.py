"""
film.py — the trial reel: "कल आ जाओ" (60 seconds).

Shot order follows timing/cues.json, which was built from the voice takes, so
the picture is cut to the narration rather than the other way round.

    python3 film.py                 # whole reel at 854x480
    python3 film.py --t0 12 --t1 30 # just a stretch, for checking a shot
    python3 film.py --still 18.9    # one frame to a PNG
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import numpy as np
import cv2

import ghibli as g
import backgrounds as B
import characters as C
import styles as ST

W, H, FPS = 854, 480, 24
PW, PH = 1240, 700
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUES = json.load(open(os.path.join(ROOT, "timing", "cues.json")))
STYLE = ST.STYLES["painted"]
DUR = CUES["duration"]


def cue_at(t, who=None):
    for c in CUES["cues"]:
        if c["t0"] <= t <= c["t1"] and (who is None or c["who"] == who):
            return c
    return None


def speaking(t):
    c = cue_at(t)
    return c if c and c["who"] != "narr" else None


def jaw_at(c, t):
    env = c.get("env")
    if not env:
        return 0.0
    i = int((t - c["t0"]) * 50)
    if i < 0 or i >= len(env):
        return 0.0
    return float(np.clip(env[i], 0, 1)) * 0.95


def blink(t, seed=0):
    """A blink every few seconds, 120 ms, offset per character."""
    period = 3.4 + (seed % 5) * 0.7
    ph = (t + seed * 1.37) % period
    return float(np.clip(1.0 - abs(ph - 0.06) / 0.07, 0, 1))


# ----------------------------------------------------------------------------- plates

print("painting plates...", flush=True)
PLATES = {
    "chawl": B.chawl_dusk(PW, PH),
    "meeting": B.meeting_room(PW, PH),
    "door_evening": B.builder_door(PW, PH, mood="evening"),
    "door_rain": B.builder_door(PW, PH, mood="rain"),
    "door_night": B.builder_door(PW, PH, mood="night"),
    "site": B.site_2019(PW, PH),
    "pasture": B.pasture(PW, PH),
}
NAMEPLATE = B.nameplate_text(PW, PH)

_pcache: dict = {}


def person(key, rig, w, h, frame="bust"):
    """Cached figure render — rig values are quantised so frames reuse draws."""
    k = (key, w, h, frame, round(rig.jaw, 1), round(rig.blink, 1), round(rig.turn, 2),
         round(rig.tilt, 1), round(rig.lean, 1), rig.mouth, rig.eyes,
         round(rig.brow, 1), round(rig.breathe, 1))
    if k not in _pcache:
        if len(_pcache) > 900:
            _pcache.clear()
        rgb, a = C.draw_person(C.CAST[key], rig, w, h, frame=frame)
        _pcache[k] = (STYLE.char(rgb, a), a)
    return _pcache[k]


def place(dst, rgb, a, cx, cy):
    """Composite a figure centred on (cx, cy) in screen fractions."""
    h, w = a.shape
    x0, y0 = int(cx * W - w / 2), int(cy * H - h / 2)
    xs0, ys0 = max(0, x0), max(0, y0)
    xs1, ys1 = min(W, x0 + w), min(H, y0 + h)
    if xs1 <= xs0 or ys1 <= ys0:
        return dst
    sx0, sy0 = xs0 - x0, ys0 - y0
    sub = dst[ys0:ys1, xs0:xs1]
    dst[ys0:ys1, xs0:xs1] = g.over(sub, rgb[sy0:sy0 + (ys1 - ys0), sx0:sx0 + (xs1 - xs0)],
                                   a[sy0:sy0 + (ys1 - ys0), sx0:sx0 + (xs1 - xs0)])
    return dst


# ----------------------------------------------------------------------------- shots

MEET_CAST = [("nasir", 0.12), ("joshi", 0.32), ("chairman", 0.52), ("suman", 0.71), ("young", 0.89)]
LOOK = {"joshi": 0.10, "chairman": -0.18, "suman": 0.22, "young": -0.26, "nasir": 0.30}


def shot_chawl(t, u):
    cam = g.Camera([(0.0, 0.52, 0.62, 1.00), (1.0, 0.47, 0.44, 1.20)])
    cx, cy, z = cam.at(u)
    img = PLATES["chawl"].render(W, H, cx, cy, z, drift=(0.004 * np.sin(t * 0.5), 0.003 * np.sin(t * 0.37)))
    img += g.light_shaft(H, W, origin=(0.02, 0.62), angle_deg=-18, spread=0.16,
                         length=1.5, strength=0.12 * (1 - u * 0.4), color="#ffd9a0")
    return np.clip(img, 0, 1)


def shot_meeting_wide(t, u):
    cam = g.Camera([(0.0, 0.50, 0.52, 1.02), (1.0, 0.53, 0.50, 1.10)])
    cx, cy, z = cam.at(u)
    P = PLATES["meeting"]
    img = P.render(W, H, cx, cy, z, first=0, last=2)
    fr, fa = B.ceiling_fan(PW, PH, t * 190.0)
    img = g.over(img, g.sample(fr, W, H, cx, cy, z, depth=1.0),
                 g.sample(fa, W, H, cx, cy, z, depth=1.0))
    sp = speaking(t)
    bw, bh = int(W * 0.225), int(H * 0.70)
    for i, (key, px) in enumerate(MEET_CAST):
        talking = sp is not None and sp["who"] == key
        rig = C.Rig(blink=blink(t, i * 3 + 1), jaw=jaw_at(sp, t) if talking else 0.0,
                    turn=LOOK[key] + (0.10 * np.sin(t * 0.4 + i)),
                    tilt=1.4 * np.sin(t * 0.33 + i * 1.1),
                    breathe=(t * 0.22 + i * 0.3) % 1.0,
                    brow=0.25 if talking else 0.0,
                    mouth="neutral" if talking else ("flat" if key in ("nasir", "suman") else "neutral"),
                    eyes="open" if talking else ("down" if key == "nasir" else "open"))
        rgb, a = person(key, rig, bw, bh, "bust")
        if not talking:
            rgb = rgb * 0.90
        place(img, rgb, a, px, 0.585)
    img = P.render(W, H, cx, cy, z, first=2, base=img)
    img += g.light_shaft(H, W, origin=(0.17, 0.18), angle_deg=58, spread=0.13,
                         length=1.4, strength=0.26, color="#ffe3b0")
    img += g.dust(H, W, t, n=70, strength=0.42, region=(0.05, 0.75, 0.05, 0.85))
    return np.clip(img, 0, 1)


def shot_meeting_cu(t, u, key, idx):
    P = PLATES["meeting"]
    cx = 0.30 + 0.12 * idx
    img = P.render(W, H, cx, 0.46, 1.95)
    img = g.blur(img, 3.4) * 0.86
    sp = speaking(t)
    talking = sp is not None and sp["who"] == key
    rig = C.Rig(blink=blink(t, idx * 3 + 2), jaw=jaw_at(sp, t) if talking else 0.0,
                turn=LOOK[key] * 0.6 + 0.05 * np.sin(t * 0.5),
                tilt=1.1 * np.sin(t * 0.4 + idx),
                breathe=(t * 0.25 + idx * 0.4) % 1.0, brow=0.3,
                eyes="open")
    rgb, a = person(key, rig, int(W * 0.52), int(H * 1.30), "bust")
    place(img, rgb, a, 0.50 + 0.03 * np.sin(u * 3.1), 0.66)
    img += g.light_shaft(H, W, origin=(0.12, 0.10), angle_deg=62, spread=0.17,
                         length=1.3, strength=0.22, color="#ffe3b0")
    img += g.dust(H, W, t, n=45, strength=0.5)
    return np.clip(img, 0, 1)


def shot_door(t, u, mood, year):
    P = PLATES["door_" + mood]
    cam = g.Camera([(0.0, 0.50, 0.52, 1.06), (1.0, 0.505, 0.50, 1.13)])
    cx, cy, z = cam.at(u)
    img = P.render(W, H, cx, cy, z)
    nr, na = NAMEPLATE
    img = g.over(img, g.sample(nr, W, H, cx, cy, z, depth=1.05) * (0.5 if mood == "night" else 1.0),
                 g.sample(na, W, H, cx, cy, z, depth=1.05))
    # Nasir waiting, back to us, barely lit
    rig = C.Rig(blink=0.0, turn=0.0, tilt=0.0, breathe=(t * 0.18) % 1.0, eyes="closed")
    rgb, a = person("nasir", rig, int(W * 0.30), int(H * 1.05), "half")
    dark = {"evening": 0.20, "rain": 0.15, "night": 0.10}[mood]
    place(img, rgb * dark, a, 0.255 + 0.012 * np.sin(u * 2.0), 0.74)
    if mood == "rain":
        rng = np.random.default_rng(int(t * 24))
        streak = np.zeros((H, W), np.float32)
        for _ in range(110):
            x, y = rng.integers(0, W), rng.integers(0, H)
            cv2.line(streak, (x, y), (x - 3, y + 16), 0.5, 1)
        img = np.clip(img + g.blur(streak, 0.8)[..., None] * np.float32([0.16, 0.18, 0.20]), 0, 1)
    tr, ta = g.text_layer(W, H, [{"text": year, "x": 0.90, "y": 0.12, "size": 23,
                                  "color": "#f3e2c0", "align": "r", "bold": True,
                                  "alpha": float(np.clip(u * 5, 0, 1) * np.clip((1 - u) * 5, 0, 1))}])
    return np.clip(g.over(img, tr, ta), 0, 1)


def shot_site(t, u):
    cam = g.Camera([(0.0, 0.50, 0.80, 1.16), (1.0, 0.52, 0.30, 1.02)])
    cx, cy, z = cam.at(u)
    img = PLATES["site"].render(W, H, cx, cy, z)
    img += g.light_shaft(H, W, origin=(0.84, 0.10), angle_deg=128, spread=0.12,
                         length=1.5, strength=0.20, color="#ffe4b4")
    al = float(np.clip((u - 0.18) * 4, 0, 1) * np.clip((1 - u) * 6, 0, 1))
    tr, ta = g.text_layer(W, H, [
        {"text": "2019", "x": 0.14, "y": 0.16, "size": 40, "color": "#fff0d2", "bold": True, "align": "l", "alpha": al},
        {"text": "नया FSI", "x": 0.14, "y": 0.255, "size": 25, "color": "#ffdca6", "align": "l", "alpha": al}])
    return np.clip(g.over(img, tr, ta), 0, 1)


def shot_pasture(t, u):
    cam = g.Camera([(0.0, 0.46, 0.56, 1.04), (1.0, 0.54, 0.52, 1.16)])
    cx, cy, z = cam.at(u)
    img = PLATES["pasture"].render(W, H, cx, cy, z)
    cw, ch = int(W * 0.50), int(H * 0.62)
    crgb, ca = C.draw_cow(cw, ch, head_dip=0.10 + 0.08 * np.sin(t * 0.7))
    crgb = STYLE.char(crgb, ca)
    place(img, crgb, ca, 0.355, 0.585)
    kw, kh = int(W * 0.34), int(H * 0.42)
    krgb, ka = C.draw_cow(kw, kh, calf=True, body="#f6efe3", patch="#8a7664",
                          head_dip=0.16 + 0.06 * np.sin(t * 1.1 + 1.0))
    krgb = STYLE.char(krgb, ka)
    place(img, krgb, ka, 0.650, 0.695)
    img += g.light_shaft(H, W, origin=(0.18, 0.14), angle_deg=52, spread=0.15,
                         length=1.6, strength=0.16, color="#ffe9bf")
    img += g.dust(H, W, t, n=55, strength=0.35, region=(0.1, 0.9, 0.3, 0.9))
    return np.clip(img, 0, 1)


def shot_title(t, u):
    base = np.zeros((H, W, 3), np.float32) + g.hex_rgb("#16110f")
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    warm = np.exp(-(((xx / W - 0.5) * 1.3) ** 2 + ((yy / H - 0.42) * 1.6) ** 2) / 0.22)
    base += warm[..., None] * g.hex_rgb("#4a3420") * 0.9
    a1 = float(np.clip(u * 3.4, 0, 1))
    a2 = float(np.clip((u - 0.26) * 3.2, 0, 1))
    a3 = float(np.clip((u - 0.52) * 3.0, 0, 1))
    tr, ta = g.text_layer(W, H, [
        {"text": "कल आ जाओ", "y": 0.36, "size": 52, "color": "#ffe9c2", "bold": True, "alpha": a1},
        {"text": "एक अमानत की कहानी", "y": 0.50, "size": 23, "color": "#d9c7a8", "alpha": a2},
        {"text": "अमानत में रखी चीज़ पर जो बढ़ोतरी हो, वो मालिक की है।", "y": 0.69, "size": 21, "max_w": 0.82,
         "color": "#e8d7b8", "alpha": a3},
        {"text": "Indian Contract Act, 1872 — Section 163", "y": 0.78, "size": 16,
         "color": "#b2a88d", "alpha": a3}])
    return np.clip(g.over(base, tr, ta), 0, 1)


# ----------------------------------------------------------------------------- edit

def build_shots():
    c = {i: cu for i, cu in enumerate(CUES["cues"])}
    def t0(who, n=0):
        hits = [x for x in CUES["cues"] if x["who"] == who]
        return hits[n]["t0"]
    s = []
    meet_start = [x for x in CUES["cues"] if x["shot"] == "meeting"][0]["t0"] - 0.55
    s.append(("chawl", 0.0, meet_start, lambda t, u: shot_chawl(t, u)))
    j, ch, su, yo = (t0("joshi"), t0("chairman"), t0("suman"), t0("young"))
    last_meet = [x for x in CUES["cues"] if x["shot"] == "meeting"][-1]
    s.append(("meet_wide", meet_start, j - 0.35, shot_meeting_wide))
    s.append(("cu_joshi", j - 0.35, ch - 0.30, lambda t, u: shot_meeting_cu(t, u, "joshi", 1)))
    s.append(("cu_chair", ch - 0.30, su - 0.30, lambda t, u: shot_meeting_cu(t, u, "chairman", 2)))
    s.append(("cu_suman", su - 0.30, yo - 0.30, lambda t, u: shot_meeting_cu(t, u, "suman", 3)))
    s.append(("cu_young", yo - 0.30, yo + 3.1, lambda t, u: shot_meeting_cu(t, u, "young", 4)))
    door_cues = [x for x in CUES["cues"] if x["shot"] == "door"]
    door_start = door_cues[0]["t0"] - 0.55
    s.append(("meet_wide2", yo + 3.1, door_start, shot_meeting_wide))
    kal = [x for x in CUES["cues"] if x["who"] == "seth" and x["shot"] == "door"]
    bounds = [door_start] + [k["t1"] + 0.42 for k in kal]
    moods = [("evening", "साल 2003"), ("rain", "साल 2009"), ("night", "साल 2016")]
    for i in range(3):
        m, yr = moods[i]
        s.append((f"door_{m}", bounds[i], bounds[i + 1],
                  lambda t, u, m=m, yr=yr: shot_door(t, u, m, yr)))
    site_cues = [x for x in CUES["cues"] if x["shot"] == "site"]
    past_cues = [x for x in CUES["cues"] if x["shot"] == "pasture"]
    s.append(("site", bounds[-1], past_cues[0]["t0"] - 0.45, shot_site))
    s.append(("pasture", past_cues[0]["t0"] - 0.45, past_cues[-1]["t1"] + 0.35, shot_pasture))
    s.append(("title", past_cues[-1]["t1"] + 0.35, DUR, shot_title))
    return s


SHOTS = build_shots()
NAMES = {"joshi": "जोशी काका · सेक्रेटरी", "chairman": "चेयरमैन", "suman": "सुमन ताई",
         "young": "नया सदस्य", "seth": "सेठ · बिल्डर", "nasir": "नसीर"}


def subtitle(img, t):
    c = cue_at(t)
    if not c:
        return img
    fade = float(np.clip((t - c["t0"]) * 6, 0, 1) * np.clip((c["t1"] - t) * 5, 0, 1))
    if fade <= 0.01:
        return img
    items = [{"text": c["text"], "y": 0.885, "size": 21, "max_w": 0.86,
              "color": STYLE.sub_fg if c["who"] == "narr" else STYLE.sub_hi,
              "bold": c["who"] != "narr", "alpha": fade,
              "shadow": STYLE.sub_dark_band}]
    if c["who"] != "narr":
        items.append({"text": NAMES.get(c["who"], ""), "y": 0.815, "size": 14,
                      "color": STYLE.sub_name_col, "alpha": fade * 0.9,
                      "shadow": STYLE.sub_dark_band})
    band = np.zeros((H, W), np.float32)
    band[int(H * 0.76):, :] = 1.0
    band = g.blur(band, 16) * 0.38 * fade
    if STYLE.sub_dark_band:
        img = img * (1 - band[..., None] * 0.85)
    else:
        img = np.clip(img + band[..., None] * 0.92, 0, 1)
    tr, ta = g.text_layer(W, H, items)
    return np.clip(g.over(img, tr, ta), 0, 1)


def render_frame(t):
    shot = SHOTS[-1]
    for sname, a, b, fn in SHOTS:
        if a <= t < b:
            shot = (sname, a, b, fn)
            break
    sname, a, b, fn = shot
    u = float(np.clip((t - a) / max(b - a, 1e-6), 0, 1))
    img = fn(t, u)
    img = STYLE.frame(img, t)
    img = subtitle(img, t)
    img = g.grain(img, t, strength=0.010)
    fin = 0.9
    if t < fin:
        img *= t / fin
    if t > DUR - 1.6:
        img *= max(0.0, (DUR - t) / 1.6)
    return np.clip(img, 0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--t0", type=float, default=0.0)
    ap.add_argument("--t1", type=float, default=None)
    ap.add_argument("--still", type=float, default=None)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "video.mp4"))
    ap.add_argument("--style", default="painted", choices=sorted(ST.STYLES))
    ap.add_argument("--sheet", action="store_true",
                    help="contact sheet of every style at --times")
    ap.add_argument("--times", default="2,16,36,45,58")
    args = ap.parse_args()

    global STYLE
    STYLE = ST.STYLES[args.style]

    if args.sheet:
        times = [float(x) for x in args.times.split(",")]
        rows = []
        for key in ("painted", "shadow", "woodcut", "ink", "sepia", "blueprint"):
            STYLE = ST.STYLES[key]
            _pcache.clear()
            cells = [render_frame(tt) for tt in times]
            lab, la = g.text_layer(W, H, [{"text": STYLE.name, "x": 0.03, "y": 0.09, "size": 19,
                                           "color": "#ffffff", "align": "l", "bold": True}])
            cells[0] = g.over(cells[0], lab, la)
            rows.append(np.hstack([g.to_bgr8(c) for c in cells]))
            print("  sheet:", key, flush=True)
        cv2.imwrite(args.out.replace(".mp4", "_sheet.png"), np.vstack(rows))
        print("sheet ->", args.out.replace(".mp4", "_sheet.png"))
        return

    if args.still is not None:
        cv2.imwrite(args.out.replace(".mp4", ".png"), g.to_bgr8(render_frame(args.still)))
        print("still ->", args.out.replace(".mp4", ".png"))
        return

    t1 = args.t1 if args.t1 is not None else DUR
    n = int((t1 - args.t0) * FPS)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", args.out],
        stdin=subprocess.PIPE)
    import time
    t_start = time.time()
    for i in range(n):
        t = args.t0 + i / FPS
        p.stdin.write(g.to_bgr8(render_frame(t)).tobytes())
        if i % 48 == 0:
            el = time.time() - t_start
            eta = el / max(i, 1) * (n - i)
            print(f"  {i:5d}/{n}  t={t:6.2f}  {el:5.1f}s elapsed, ~{eta:5.1f}s left", flush=True)
    p.stdin.close()
    p.wait()
    print("video ->", args.out)


if __name__ == "__main__":
    main()
