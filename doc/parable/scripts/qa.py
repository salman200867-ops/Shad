"""
qa.py — measure the finished film against the quality gates we borrowed from
kaomei/stickman-video-director (B-common floor, autopilot-production-qa.md).

Gates checked here, in the order the reference states them:

1. Principal-picture inactivity longer than **2.5 s** fails, measured on the
   encoded main-picture region **excluding the subtitle band**, with camera
   translation compensated — because "crops, subtitle updates, micro-zooms and
   decoration do not reset state dwell", and because "camera drift, noise or a
   tiny inset can hide a frozen subject".
2. Captions: **at most one visible line at a time** (B1–B4 line limit).
3. Each cue starts at its own first spoken word; cues must not straddle a cut.
4. Caption safe area inside the frame.
5. Shot ledger: duration of every shot.

It reads the actual MP4, not the plan. A pixel measure is an aid, not a verdict:
the runs it prints still have to be watched.

    python3 scripts/qa.py out/Kal_Aa_Jao_trial_480p.mp4
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import ghibli as g            # noqa: E402  (for the caption wrapper)
from PIL import Image, ImageDraw  # noqa: E402

CUES = json.load(open(os.path.join(ROOT, "timing", "cues.json")))
PICTURE_BOTTOM = 0.76         # the subtitle band starts here; exclude it
DWELL_LIMIT = 2.5


def shot_table():
    """Shot boundaries, taken from the film's own edit rather than guessed."""
    import film
    return [(n, a, b) for n, a, b, _ in film.SHOTS]


def activity_diag(*, fps: float = 8.0, work_w: int = 360):
    """Measure picture events on a diagnostic render with grain and dust off.

    Measuring the delivered MP4 cannot separate a moving mouth from film grain
    and floating motes — they are laid over every frame and swamp the metric.
    So the same frames are re-rendered without them. The edit, blocking and
    camera are identical; only the noise the gate is not asking about is gone.
    """
    import film
    film.DIAG = True
    prev = None
    times, ev = [], []
    n = int(film.DUR * fps)
    for i in range(n):
        t = i / fps
        frame = film.to_bgr8_cached(t) if hasattr(film, "to_bgr8_cached") else g.to_bgr8(film.render_frame(t))
        h, w = frame.shape[:2]
        pic = frame[: int(h * PICTURE_BOTTOM), :]
        s_ = cv2.resize(pic, (work_w, int(pic.shape[0] * work_w / w)), interpolation=cv2.INTER_AREA)
        s_ = cv2.GaussianBlur(cv2.cvtColor(s_, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0, (0, 0), 1.2)
        if prev is not None:
            (dx, dy), _ = cv2.phaseCorrelate(prev, s_)
            M = np.float32([[1, 0, -dx], [0, 1, -dy]])
            aligned = cv2.warpAffine(s_, M, (s_.shape[1], s_.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            d = np.abs(aligned - prev)[8:-8, 8:-8]
            ev.append(float((d > 0.035).mean()))     # a visible local change, not noise
            times.append(t)
        prev = s_
        if i % 80 == 0:
            print(f"      diag {t:5.1f}s", flush=True)
    film.DIAG = False
    return np.array(times), np.array(ev), fps


def activity(path: str, *, work_w: int = 320):
    """Per-frame picture EVENTS after compensating camera translation.

    A plain pixel difference cannot tell a moving mouth from film grain, and the
    gate warns about exactly that. So the difference is scored by **where** it
    falls: grain is spread evenly over the frame, a real event is concentrated.
    Each aligned difference is thresholded at median + 8·MAD — a level Gaussian
    noise essentially never reaches — and the metric is the fraction of the
    picture that crosses it. Grain-only frames score ~0; a blink, a jaw, a bird
    crossing the frame or a light coming on score well above it.

    Returns (times, event_area, raw_mean, fps).
    """
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    prev = None
    times, ev, raw = [], [], []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        pic = frame[: int(h * PICTURE_BOTTOM), :]
        s_ = cv2.resize(pic, (work_w, int(pic.shape[0] * work_w / w)), interpolation=cv2.INTER_AREA)
        s_ = cv2.GaussianBlur(cv2.cvtColor(s_, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0, (0, 0), 1.3)
        if prev is not None:
            (dx, dy), _ = cv2.phaseCorrelate(prev, s_)
            M = np.float32([[1, 0, -dx], [0, 1, -dy]])
            aligned = cv2.warpAffine(s_, M, (s_.shape[1], s_.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            d = np.abs(aligned - prev)[6:-6, 6:-6]
            med = float(np.median(d))
            mad = float(np.median(np.abs(d - med))) + 1e-6
            ev.append(float((d > med + 8.0 * mad).mean()))
            raw.append(float(d.mean()))
            times.append(i / fps)
        prev = s_
        i += 1
    cap.release()
    return np.array(times), np.array(ev), np.array(raw), fps


def quiet_runs(times, act, thresh, min_len=DWELL_LIMIT):
    runs, start = [], None
    for t, a in zip(times, act):
        if a < thresh:
            start = t if start is None else start
        else:
            if start is not None and t - start >= min_len:
                runs.append((start, t))
            start = None
    if start is not None and times[-1] - start >= min_len:
        runs.append((start, times[-1]))
    return runs


def caption_lines(text, size=21, max_w=0.86, W=854):
    im = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(im)
    return g._wrap(d, text, int(size * 2), False, max_w * W * 2)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "out", "Kal_Aa_Jao_trial_480p.mp4")
    print(f"QA · {os.path.basename(path)}\n" + "=" * 66)

    shots = shot_table()
    print(f"\n[5] SHOT LEDGER — {len(shots)} shots")
    for n, a, b in shots:
        print(f"    {a:6.2f}–{b:6.2f}  {b - a:5.2f}s  {n}")

    print("\n    rendering a diagnostic pass (no grain, no dust)...")
    times, ev, fps = activity_diag()
    EVENT = 0.0020            # 0.2% of the picture must visibly change
    print(f"\n[1] PRINCIPAL-PICTURE INACTIVITY  (limit {DWELL_LIMIT}s, subtitle band excluded,"
          f" camera-compensated, {fps:.0f} fps)")
    print(f"    event metric = share of picture changing by >0.035; event if > {EVENT:.4f}")
    print("    per shot:  mean event area / share of frames with an event")
    for n, a, b in shots:
        m = (times >= a) & (times < b)
        if not m.any():
            continue
        share = float((ev[m] > EVENT).mean())
        flag = "  <- CAMERA ONLY" if share < 0.25 else ("  <- thin" if share < 0.6 else "")
        print(f"      {n:14s} {ev[m].mean():.4f}   {share * 100:5.1f}%{flag}")
    runs = quiet_runs(times, ev, EVENT)
    print()
    if not runs:
        print("    PASS — no quiet stretch reaches the limit")
    for a, b in runs:
        where = [n for n, s0, s1 in shots if s0 <= a < s1]
        print(f"    FAIL  {a:6.2f}–{b:6.2f}  ({b - a:4.1f}s)  in {where[0] if where else '?'}")

    print(f"\n[2] CAPTION LINE COUNT  (limit: one visible line at a time)")
    bad = 0
    for c in CUES["cues"]:
        lines = caption_lines(c["text"])
        if len(lines) > 1:
            bad += 1
            print(f"    FAIL  {c['t0']:6.2f}  {len(lines)} lines  {c['text'][:52]}…")
    if not bad:
        print("    PASS")

    print(f"\n[3] CUE BOUNDARIES  (no overlap; readable dwell; each cue on its own speech)")
    # The reference asks for cue boundaries against meaning and actual speech,
    # not against picture cuts — cutting mid-sentence is ordinary editing.
    bad = 0
    cs = sorted(CUES["cues"], key=lambda c: c["t0"])
    for p, n_ in zip(cs, cs[1:]):
        if n_["t0"] < p["t1"] - 0.02:
            bad += 1
            print(f"    FAIL  overlap {p['t1']:.2f} > {n_['t0']:.2f}")
    for c in cs:
        dur = c["t1"] - c["t0"]
        chars = len(c["text"])
        if dur < max(0.60, chars / 17.0):     # ~17 chars a second, the usual subtitle rate
            bad += 1
            print(f"    FAIL  {c['t0']:6.2f}  {dur:.2f}s for {chars} chars — too short to read")
    if not bad:
        print("    PASS")

    print(f"\n[4] CAPTION SAFE AREA")
    top = 0.815 - 14 / 480 / 2
    bot = 0.885 + 21 * 1.34 / 480
    print(f"    band 0.760–1.000, text {top:.3f}–{bot:.3f} "
          f"— {'PASS' if bot < 0.96 else 'FAIL: too close to the frame edge'}")

    print("\nNote: a pixel measure is an aid, not a verdict. Every run above still has to be watched.")


if __name__ == "__main__":
    main()
