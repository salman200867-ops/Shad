"""Vintage / archival visuals: illustrative island map, the 1874 reconstruction
sequence, and the tear-off calendar. All drawings are clearly labelled as
ILLUSTRATIVE — no real seal, document or photograph is imitated."""
import math, random
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from board_engine import font, paper_noise, ease, ease_out, clamp01, text_rgba, overlay_text

INK = (62, 44, 28)


def parchment(w, h, seed=2):
    rng = np.random.default_rng(seed)
    a = paper_noise(w, h, (226, 205, 160), 9, seed).astype(np.float32)
    st = cv2.GaussianBlur(rng.random((h // 16 + 1, w // 16 + 1)).astype(np.float32), (0, 0), 2.5)
    st = cv2.resize(st, (w, h), interpolation=cv2.INTER_CUBIC)
    a *= (0.86 + 0.22 * st)[..., None]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum.reduce([xx, yy, w - xx, h - yy]) / (0.08 * min(w, h))
    a *= (0.62 + 0.38 * np.clip(edge, 0, 1) ** 0.6)[..., None]
    return np.clip(a, 0, 255).astype(np.uint8)


# Approximate outline of the island city (schematic, north up), in a 1000x1000 frame.
ISLAND = [(330, 60), (430, 40), (560, 55), (640, 110), (655, 220), (625, 320), (612, 420), (645, 470), (615, 540),
          (598, 620), (605, 700), (565, 760), (548, 830), (522, 900), (508, 975), (492, 978), (496, 880), (490, 800),
          (500, 735), (470, 690), (432, 645), (400, 660), (362, 718), (345, 690), (352, 640), (330, 560), (300, 450),
          (280, 350), (300, 250), (310, 150), (290, 100)]
PLACES = [('MAHIM', 335, 120, 0), ('SION', 555, 95, 0), ('PAREL', 520, 300, 0), ('WORLI', 330, 400, 0),
          ('BYCULLA', 568, 505, 0), ('MAZAGON', 700, 455, 0), ('KAMATHIPURA', 470, 575, 0), ('GIRGAUM', 440, 625, 0),
          ('MALABAR HILL', 330, 745, 0), ('FORT', 575, 735, 0), ('COLABA', 560, 915, 0)]
SEA = [('ARABIAN SEA', 120, 620, 90), ('BACK BAY', 415, 800, 0), ('HARBOUR', 820, 640, 90), ('MAHIM BAY', 220, 130, 0)]
MARKER = (505, 560)  # schematic location of C.S. 51 (2nd Kamathipura Street, Byculla Division)


def make_map(W=2400, H=1620):
    sx = lambda x: 1200 + (x - 500) * 2.5
    sy = lambda y: 40 + y * 1.54
    img = Image.fromarray(parchment(W, H)).convert('RGB')
    d = ImageDraw.Draw(img, 'RGBA')
    # sea hatching
    for y in range(0, H, 14):
        d.line([(0, y), (W, y)], fill=(120, 95, 60, 38), width=2)
    # graticule
    for x in range(0, W, 300):
        d.line([(x, 0), (x, H)], fill=(110, 80, 50, 60), width=2)
    for y in range(0, H, 300):
        d.line([(0, y), (W, y)], fill=(110, 80, 50, 60), width=2)
    poly = [(sx(x), sy(y)) for x, y in ISLAND]
    d.polygon(poly, fill=(232, 214, 172, 255))
    for k, wd in ((0, 9), (14, 3)):
        off = [(x + (k if x > 1200 else -k), y) for x, y in poly]
        d.line(off + [off[0]], fill=INK + (255 if k == 0 else 120,), width=wd, joint='curve')
    # terrain stipple + roads
    rng = random.Random(4)
    for _ in range(1400):
        x, y = rng.uniform(300, 650), rng.uniform(60, 960)
        X, Y = sx(x), sy(y)
        if _inside(poly, X, Y):
            d.point((X, Y), fill=INK + (90,))
    roads = [[(500, 735), (520, 640), (540, 560), (560, 470), (560, 380), (540, 280), (520, 150)],
             [(440, 650), (500, 600), (580, 560), (620, 520)], [(350, 640), (420, 600), (480, 560)],
             [(540, 560), (470, 520), (400, 470), (320, 420)]]
    for r in roads:
        d.line([(sx(x), sy(y)) for x, y in r], fill=(120, 70, 40, 150), width=5, joint='curve')
    for name, x, y, rot in PLACES:
        _label(img, name, sx(x), sy(y), 'serif_b', 44, rot)
    for name, x, y, rot in SEA:
        _label(img, name, sx(x), sy(y), 'serif_i', 62, rot, col=(95, 70, 45))
    # compass rose
    cx, cy, r = 360, 1300, 150
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK + (200,), width=4)
    for a in range(0, 360, 45):
        L = r * (1.0 if a % 90 == 0 else 0.6)
        ra = math.radians(a - 90)
        p = [(cx + L * math.cos(ra), cy + L * math.sin(ra)), (cx + 18 * math.cos(ra + 1.6), cy + 18 * math.sin(ra + 1.6)),
             (cx + 18 * math.cos(ra - 1.6), cy + 18 * math.sin(ra - 1.6))]
        d.polygon(p, fill=INK + (220,))
    _label(img, 'N', cx, cy - r - 45, 'serif_b', 60, 0)
    # cartouche
    cw, ch = 820, 250
    x0, y0 = W - cw - 90, 80
    d.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(236, 220, 182, 235), outline=INK + (255,), width=6)
    d.rectangle([x0 + 14, y0 + 14, x0 + cw - 14, y0 + ch - 14], outline=INK + (180,), width=2)
    _label(img, 'ISLAND OF BOMBAY', x0 + cw / 2, y0 + 80, 'serif_b', 74, 0)
    _label(img, 'ILLUSTRATIVE MAP — NOT TO SCALE', x0 + cw / 2, y0 + 165, 'serif_i', 40, 0)
    out = np.asarray(img)
    mx, my = sx(MARKER[0]) / W, sy(MARKER[1]) / H
    return out, (mx, my)


def _inside(poly, x, y):
    n, ins = len(poly), False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            ins = not ins
        j = i
    return ins


def _label(img, text, x, y, fk, px, rot, col=INK):
    f = font(fk, px)
    bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    t = Image.new('RGBA', (tw + 20, th + 20), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((10 - bb[0], 10 - bb[1]), text, font=f, fill=col + (255,))
    if rot:
        t = t.rotate(rot, expand=True, resample=Image.BICUBIC)
    img.paste(t, (int(x - t.width / 2), int(y - t.height / 2)), t)


# ------------------------------------------------------------ 1874 reconstruction layer
class Vintage1874:
    """Full-screen sepia sequence: 'BOMBAY · 1874' + a lease scroll being inked.
    Clearly tagged ILLUSTRATIVE RECONSTRUCTION."""

    def __init__(self, W, H, t0, t1, fade=0.7):
        self.W, self.H, self.t0, self.t1, self.fade = W, H, t0, t1, fade
        S = H / 480
        self.S = S
        bg = Image.fromarray(parchment(int(W * 1.12), int(H * 1.12), seed=9))
        d = ImageDraw.Draw(bg, 'RGBA')
        bw, bh = bg.size
        # generic colonial-era skyline silhouette (illustrative, not a specific building)
        base = int(bh * 0.86)
        rng = random.Random(3)
        x = 0
        while x < bw:
            w = rng.randint(int(60 * S), int(130 * S)); h = rng.randint(int(40 * S), int(95 * S))
            d.rectangle([x, base - h, x + w, base], fill=(92, 66, 40, 120))
            for k in range(3):
                ax = x + w * (k + 1) / 4
                d.ellipse([ax - 6 * S, base - h + 12 * S, ax + 6 * S, base - h + 30 * S], fill=(226, 205, 160, 110))
            x += w + rng.randint(4, int(16 * S))
        tx = int(bw * 0.74)
        d.rectangle([tx, base - 190 * S, tx + 42 * S, base], fill=(84, 60, 36, 150))
        d.polygon([(tx - 6 * S, base - 190 * S), (tx + 21 * S, base - 240 * S), (tx + 48 * S, base - 190 * S)], fill=(84, 60, 36, 150))
        d.ellipse([tx + 7 * S, base - 175 * S, tx + 35 * S, base - 147 * S], fill=(226, 205, 160, 160))
        d.rectangle([0, base, bw, bh], fill=(90, 70, 46, 80))
        self.bg = np.asarray(bg).astype(np.float32)
        self.title = text_rgba([('BOMBAY PRESIDENCY', 'serif_b', int(20 * S), (70, 46, 26))], shadow=False)
        self.year = text_rgba([('1874', 'serif_b', int(110 * S), (58, 36, 20))], shadow=False)
        self.scroll_lines = [('GOVERNMENT LEASE', 'serif_b', int(26 * S)), ('TERM — 99 YEARS', 'serif_b', int(22 * S)),
                             ('commencing 1st May 1874', 'serif_i', int(18 * S))]
        self.scroll = text_rgba([(t, f, p, (60, 38, 22)) for t, f, p in self.scroll_lines], shadow=False)
        self.tag = text_rgba([('ILLUSTRATIVE RECONSTRUCTION', 'type_b', int(11 * S), (80, 56, 34))], shadow=False)
        rng = np.random.default_rng(5)
        self.scratch = [(rng.uniform(0, W), rng.uniform(0.3, 1.2)) for _ in range(40)]

    def alpha(self, t):
        if t < self.t0 or t > self.t1:
            return 0.0
        return min(ease((t - self.t0) / self.fade), ease((self.t1 - t) / self.fade))

    def __call__(self, t, frame):
        a = self.alpha(t)
        if a <= 0:
            return frame
        W, H, S = self.W, self.H, self.S
        u = (t - self.t0) / (self.t1 - self.t0)
        z = 1.0 + 0.06 * u
        bh, bw = self.bg.shape[:2]
        M = np.array([[z, 0, W / 2 - z * bw / 2 + 10 * S * u], [0, z, H / 2 - z * bh / 2]], np.float32)
        v = cv2.warpAffine(self.bg, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        v = overlay_text(v, self.title, W / 2, H * 0.17, ease((t - self.t0 - 0.3) / 0.8))
        # year: ink-bleed reveal left->right
        yr = self.year.copy()
        rv = ease((t - self.t0 - 0.5) / 1.4)
        cut = int(yr.shape[1] * rv)
        yr[:, cut:, 3] = 0
        v = overlay_text(v, yr, W / 2, H * 0.36, 1.0)
        # scroll card with typed lines
        sc = self.scroll.copy()
        rv2 = ease((t - self.t0 - 1.9) / 1.6)
        sc[int(sc.shape[0] * rv2):, :, 3] = 0
        sw, sh = sc.shape[1] + int(40 * S), sc.shape[0] + int(16 * S)
        if rv2 > 0:
            x0, y0 = int(W / 2 - sw / 2), int(H * 0.62 - sh / 2)
            pa = ease((t - self.t0 - 1.7) / 0.5)
            roi = v[y0:y0 + sh, x0:x0 + sw]
            roi[:] = roi * (1 - 0.35 * pa) + np.array([238, 222, 186], np.float32) * 0.35 * pa
            cv2.rectangle(v, (x0, y0), (x0 + sw, y0 + sh), (90, 62, 36), max(1, int(1.5 * S)), cv2.LINE_AA)
            v = overlay_text(v, sc, W / 2, H * 0.62, 1.0)
        v = overlay_text(v, self.tag, W - self.tag.shape[1] / 2 - 10 * S, H - 16 * S, 0.9)
        # film damage: scratches + dust + flicker
        rng = np.random.default_rng(int(t * 24))
        for x, s in self.scratch[:3]:
            if rng.random() < 0.35:
                xx = int((x + rng.normal(0, 30)) % W)
                cv2.line(v, (xx, 0), (xx + int(rng.normal(0, 6)), H), (240, 225, 190), 1, cv2.LINE_AA)
        for _ in range(rng.integers(2, 7)):
            cv2.circle(v, (int(rng.uniform(0, W)), int(rng.uniform(0, H))), int(rng.uniform(1, 2.5 * S)), (50, 36, 24), -1, cv2.LINE_AA)
        v *= 0.94 + 0.06 * rng.random()
        return frame * (1 - a) + v * a


# ------------------------------------------------------------ calendar (dynamic sprite)
class Calendar:
    """Tear-off calendar: counts 1874 -> 1973, then stops at 30 APRIL 1973."""

    def __init__(self, t_count0, t_count1, W=520, H=640):
        self.t0, self.t1, self.W, self.H = t_count0, t_count1, W, H
        self.pad = 30
        self.content = (self.pad, self.pad, self.pad + W, self.pad + H)

    def frame(self, key):
        W, H, pad = self.W, self.H, self.pad
        im = Image.new('RGBA', (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
        sh = Image.new('L', im.size, 0)
        ImageDraw.Draw(sh).rectangle([pad + 10, pad + 16, pad + W + 10, pad + H + 16], fill=150)
        im.putalpha(sh.filter(ImageFilter.GaussianBlur(12)))
        page = Image.fromarray(paper_noise(W, H, (244, 240, 230), 5, 3)).convert('RGBA')
        d = ImageDraw.Draw(page)
        d.rectangle([0, 0, W, 110], fill=(128, 22, 24, 255))
        for x in range(60, W, 80):
            d.ellipse([x - 11, 28, x + 11, 50], fill=(40, 30, 25, 255))
        if key[0] == 'year':
            yr = key[1]
            _ctext(d, 'LEASE YEAR', W / 2, 160, 'type_b', 38, (90, 80, 70))
            _ctext(d, str(yr), W / 2, 330, 'serif_b', 190, (30, 26, 24))
            _ctext(d, f'{yr - 1874} / 99 YEARS', W / 2, 500, 'type_b', 42, (150, 30, 28))
        else:
            _ctext(d, 'APRIL', W / 2, 170, 'serif_b', 70, (160, 26, 26))
            _ctext(d, '30', W / 2, 340, 'serif_b', 230, (30, 26, 24))
            _ctext(d, '1973', W / 2, 530, 'serif_b', 96, (30, 26, 24))
        im.alpha_composite(page, (pad, pad))
        return np.asarray(im)

    def __call__(self, t):
        if t < self.t1:
            u = ease((t - self.t0) / (self.t1 - self.t0))
            key = ('year', int(round(1874 + 99 * u)))
        else:
            key = ('final',)
        return key, self.frame(key)


def _ctext(d, text, cx, cy, fk, px, col):
    f = font(fk, px)
    bb = f.getbbox(text)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), text, font=f, fill=col)
