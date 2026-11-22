"""AI GEEK evidence-board engine — resolution/FPS independent.

World space: a large virtual cork board (BOARD_W x BOARD_H world units).
A virtual camera (center, view-width, roll) maps world -> screen. All screen
sizes (line widths, fonts, grain) scale with S = H/480 so 480p and 720p
renders share one timeline.

Speed: sprites carry mip-map pyramids and are warped only inside their screen
bounding box; static textures/vignette/grain/LUTs are precomputed once.
"""
import math, random
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

F = {
    'serif_b': '/usr/share/fonts/truetype/crosextra/Caladea-Bold.ttf',
    'serif': '/usr/share/fonts/truetype/crosextra/Caladea-Regular.ttf',
    'serif_i': '/usr/share/fonts/truetype/crosextra/Caladea-Italic.ttf',
    'type_b': '/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf',
    'type': '/usr/share/fonts/truetype/freefont/FreeMono.ttf',
    'sans_b': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    'sans': '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    'deva_b': '/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf',
    'deva': '/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf',
}
_fc = {}


def font(key, px):
    k = (key, int(px))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(F[key], int(px), layout_engine=ImageFont.Layout.RAQM)
    return _fc[k]


import re as _re
_DEV = _re.compile(r'([\u0900-\u097F\u200c\u200d]+(?:[ \u0964\u2026.,?!-]*[\u0900-\u097F\u200c\u200d]+)*)')


def _runs(text, fk, px):
    """Split mixed Hindi/English text into (run, font) pieces (Noto Devanagari lacks Latin glyphs)."""
    if not fk.startswith('deva'):
        return [(text, font(fk, px))]
    lat = font('sans_b' if fk == 'deva_b' else 'sans', int(px * 0.92))
    dev = font(fk, px)
    out = []
    for i, part in enumerate(_DEV.split(text)):
        if part:
            out.append((part, dev if i % 2 else lat))
    return out


def tbox(text, fk, px):
    """bbox (x0, y0, x1, y1) relative to a left-baseline origin."""
    rs = _runs(text, fk, px)
    w = sum(f.getlength(r) for r, f in rs)
    top = min(f.getbbox(r, anchor='ls')[1] for r, f in rs)
    bot = max(f.getbbox(r, anchor='ls')[3] for r, f in rs)
    return (0, top, int(w + 1), bot)


def tdraw(d, x, y_top, text, fk, px, fill):
    """Draw text whose bbox top-left is at (x, y_top)."""
    bb = tbox(text, fk, px)
    xb, yb = x, y_top - bb[1]
    for r, f in _runs(text, fk, px):
        d.text((xb, yb), r, font=f, fill=fill, anchor='ls')
        xb += f.getlength(r)


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ease(x):
    x = clamp01(x)
    return x * x * x * (x * (6 * x - 15) + 10)  # smootherstep


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def back_out(x, s=1.4):
    x = clamp01(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def mat3(m):
    return np.vstack([m, [0, 0, 1]])


# ---------------------------------------------------------------- textures / cards
def paper_noise(w, h, base=(242, 235, 218), amt=10, seed=0):
    rng = np.random.default_rng(seed)
    n = cv2.GaussianBlur(rng.normal(0, 1, (h // 4 + 1, w // 4 + 1)).astype(np.float32), (0, 0), 1.2)
    n = cv2.resize(n, (w, h)) + rng.normal(0, 0.35, (h, w)).astype(np.float32)
    a = np.empty((h, w, 3), np.float32)
    for c in range(3):
        a[..., c] = base[c] + n * amt
    return np.clip(a, 0, 255).astype(np.uint8)


def make_card(img, border=0.035, paper=(244, 238, 224), shadow=0.55, seed=0):
    """Mount a document crop on a paper card with a soft drop shadow (RGBA)."""
    img = img.convert('RGB')
    w, h = img.size
    b = int(max(w, h) * border) + 6
    cw, ch = w + 2 * b, h + 2 * b
    card = Image.fromarray(paper_noise(cw, ch, paper, 6, seed))
    card.paste(img, (b, b))
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, cw - 1, ch - 1], outline=(200, 190, 170), width=max(2, b // 10))
    pad = int(max(cw, ch) * 0.05)
    W, H = cw + 2 * pad, ch + 2 * pad
    sh = np.zeros((H, W), np.float32)
    off = int(pad * 0.35)
    sh[pad + off:pad + off + ch, pad + off // 2:pad + off // 2 + cw] = 1
    sh = cv2.GaussianBlur(sh, (0, 0), pad * 0.35) * shadow
    out = np.zeros((H, W, 4), np.uint8)
    out[..., 3] = (sh * 255).astype(np.uint8)
    out[pad:pad + ch, pad:pad + cw, :3] = np.asarray(card)
    out[pad:pad + ch, pad:pad + cw, 3] = 255
    return out, (pad + b, pad + b, pad + b + w, pad + b + h)


def make_tag(lines, paper=(238, 228, 204), pad=(38, 26), tape=True, seed=1, ink=(30, 26, 22), align='center', shadow=0.5):
    """Typed paper label. lines: list of (text, fontkey, px, color|None)."""
    ims = []
    for text, fk, px, col in lines:
        ims.append((text, (fk, px), tbox(text, fk, px), col or ink))
    tw = max(bb[2] - bb[0] for _, _, bb, _ in ims)
    lh = [int(bb[3] - bb[1]) + int(f[1] * 0.35) for _, f, bb, _ in ims]
    W, H = tw + 2 * pad[0], sum(lh) + 2 * pad[1]
    im = Image.fromarray(paper_noise(W, H, paper, 7, seed)).convert('RGBA')
    d = ImageDraw.Draw(im)
    y = pad[1]
    for (text, f, bb, col), l in zip(ims, lh):
        x = pad[0] + ((tw - (bb[2] - bb[0])) // 2 if align == 'center' else 0)
        tdraw(d, x, y, text, f[0], f[1], col)
        y += l
    a = np.asarray(im).copy()
    if tape:
        rng = random.Random(seed)
        for cx in (int(W * 0.12), int(W * 0.88)):
            tw2, th2 = int(min(W, H) * 0.55), int(min(W, H) * 0.22)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ov).rectangle([cx - tw2 // 2, -th2 // 3, cx + tw2 // 2, th2], fill=(235, 225, 190, 150))
            ov = ov.rotate(rng.uniform(-12, 12), center=(cx, 0))
            a = np.asarray(Image.alpha_composite(Image.fromarray(a), ov)).copy()
    return add_shadow(a, shadow)


def add_shadow(rgba, strength=0.5):
    h, w = rgba.shape[:2]
    pad = int(max(w, h) * 0.06) + 4
    H, W = h + 2 * pad, w + 2 * pad
    out = np.zeros((H, W, 4), np.uint8)
    al = np.zeros((H, W), np.float32)
    off = int(pad * 0.4)
    al[pad + off:pad + off + h, pad + off // 2:pad + off // 2 + w] = rgba[..., 3] / 255.0
    al = cv2.GaussianBlur(al, (0, 0), pad * 0.3) * strength
    out[..., 3] = (al * 255).astype(np.uint8)
    src = rgba.astype(np.float32) / 255
    dst = out.astype(np.float32) / 255
    sa = src[..., 3:4]
    region = dst[pad:pad + h, pad:pad + w]
    region[..., :3] = src[..., :3] * sa + region[..., :3] * (1 - sa)
    region[..., 3:4] = sa + region[..., 3:4] * (1 - sa)
    out = (np.clip(dst, 0, 1) * 255).astype(np.uint8)
    return out, (pad, pad, pad + w, pad + h)


def make_stamp(text_lines, color=(178, 22, 24), px=120, seed=3):
    """Rubber-stamp graphic (generic, not an official seal)."""
    fs = [font('sans_b', px if i == 0 else int(px * 0.62)) for i in range(len(text_lines))]
    bbs = [f.getbbox(t) for f, t in zip(fs, text_lines)]
    tw = max(b[2] - b[0] for b in bbs)
    lh = [b[3] - b[1] + int(px * 0.28) for b in bbs]
    pad = int(px * 0.45)
    W, H = tw + 2 * pad, sum(lh) + 2 * pad
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    lw = int(px * 0.09)
    d.rectangle([lw, lw, W - lw, H - lw], outline=255, width=lw)
    d.rectangle([lw * 3, lw * 3, W - lw * 3, H - lw * 3], outline=255, width=max(2, lw // 3))
    y = pad
    for f, t, b, l in zip(fs, text_lines, bbs, lh):
        d.text(((W - (b[2] - b[0])) // 2 - b[0], y - b[1]), t, font=f, fill=255)
        y += l
    m = np.asarray(im).astype(np.float32) / 255
    rng = np.random.default_rng(seed)
    grit = cv2.GaussianBlur(rng.random((H, W)).astype(np.float32), (0, 0), 1.5)
    blot = cv2.GaussianBlur(rng.random((H // 8 + 1, W // 8 + 1)).astype(np.float32), (0, 0), 1)
    blot = cv2.resize(blot, (W, H))
    m = m * np.clip((grit - 0.33) * 4, 0, 1) * np.clip(0.55 + blot * 0.9, 0, 1)
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = color
    out[..., 3] = (np.clip(m, 0, 1) * 235).astype(np.uint8)
    return out, (0, 0, W, H)


def cork_board(w, h, seed=7):
    """Dark investigative board texture (charcoal-brown cork + light falloff)."""
    rng = np.random.default_rng(seed)
    base = np.array([52, 40, 31], np.float32)
    n1 = cv2.resize(rng.normal(0, 1, (h // 3, w // 3)).astype(np.float32), (w, h))
    n2 = cv2.GaussianBlur(rng.normal(0, 1, (h // 40, w // 40)).astype(np.float32), (0, 0), 2)
    n2 = cv2.resize(n2, (w, h), interpolation=cv2.INTER_CUBIC)
    speck = (rng.random((h, w)) > 0.985).astype(np.float32)
    a = np.empty((h, w, 3), np.float32)
    for c in range(3):
        a[..., c] = base[c] + n1 * 9 + n2 * 10 - speck * 18
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    light = 1.0 - 0.25 * (((xx / w - 0.5) * 1.6) ** 2 + ((yy / h - 0.45) * 1.6) ** 2)
    a *= light[..., None]
    return np.clip(a, 0, 255).astype(np.uint8)


def pyramid(img, levels=6):
    out = [img]
    for _ in range(levels - 1):
        if min(out[-1].shape[:2]) < 16:
            break
        out.append(cv2.pyrDown(out[-1]))
    return out


# ---------------------------------------------------------------- scene objects
class Sprite:
    def __init__(self, name, rgba, content, x, y, w, rot=0.0, t_in=0.0, anim='drop', dur=0.7, pin=True, z=0,
                 t_out=None, alpha=1.0):
        self.name, self.x, self.y, self.w, self.rot = name, x, y, w, math.radians(rot)
        self.t_in, self.anim, self.dur, self.pin, self.z, self.t_out, self.alpha = t_in, anim, dur, pin, z, t_out, alpha
        self.content = content
        self.set_image(rgba)
        self.dynamic = None  # optional callable t -> (key, rgba)
        self._cache = {}

    def set_image(self, rgba):
        self.rgba = rgba
        self.levels = pyramid(rgba)
        c = self.content
        self.k = self.w / (c[2] - c[0])
        self.h = (c[3] - c[1]) * self.k

    def center_img(self):
        c = self.content
        return ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)

    def M_world(self, t=None):
        """2x3 sprite-pixel -> world transform (with entrance animation if t given)."""
        s, dx, dy, a = 1.0, 0.0, 0.0, 1.0
        if t is not None:
            p = (t - self.t_in) / self.dur
            if self.anim == 'drop':
                e = ease_out(p)
                s, dy, a = 1 + 0.22 * (1 - e), -self.h * 0.06 * (1 - e), clamp01(p * 2.2)
            elif self.anim == 'stamp':
                e = ease_out(p * 1.15)
                s, a = 1 + 0.9 * (1 - e), clamp01(p * 4)
            elif self.anim == 'fade':
                a = ease(p)
            elif self.anim == 'grow':
                s, a = 0.6 + 0.4 * back_out(p), clamp01(p * 2.5)
            if self.t_out is not None:
                a *= 1 - ease((t - self.t_out) / 0.6)
        k = self.k * s
        cs, sn = math.cos(self.rot) * k, math.sin(self.rot) * k
        cix, ciy = self.center_img()
        cwx, cwy = self.x + self.w / 2 + dx, self.y + self.h / 2 + dy
        tx = cwx - (cs * cix - sn * ciy)
        ty = cwy - (sn * cix + cs * ciy)
        return np.array([[cs, -sn, tx], [sn, cs, ty]]), a

    def world_pt(self, u, v):
        c = self.content
        M, _ = self.M_world()
        p = np.array([c[0] + u * (c[2] - c[0]), c[1] + v * (c[3] - c[1]), 1.0])
        return M @ p

    def visible(self, t):
        return t >= self.t_in and (self.t_out is None or t < self.t_out + 0.6)


class Highlight:
    """kind: marker | circle | underline | bar | box"""
    def __init__(self, sprite, box, t0, kind='marker', dur=0.8, color=None, t_out=None, width=1.0):
        self.s, self.box, self.t0, self.kind, self.dur, self.t_out, self.width = sprite, box, t0, kind, dur, t_out, width
        self.color = color or {'marker': (255, 214, 64), 'circle': (205, 24, 22), 'underline': (205, 24, 22),
                               'bar': (196, 30, 28), 'box': (205, 24, 22)}[kind]
        self.seed = random.random() * 10


class String:
    def __init__(self, a, b, t0, dur=1.0, sag=0.07, color=(170, 18, 20)):
        self.a, self.b, self.t0, self.dur, self.sag, self.color = a, b, t0, dur, sag, color


class Camera:
    def __init__(self, keys, W, H):
        self.keys = sorted(keys, key=lambda k: k[0])
        self.W, self.H = W, H
        self.shakes = []

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            k = ks[0]; cx, cy, vw = k[1], k[2], k[3]
        elif t >= ks[-1][0]:
            k = ks[-1]; cx, cy, vw = k[1], k[2], k[3]
        else:
            i = max(j for j in range(len(ks)) if ks[j][0] <= t)
            a, b = ks[i], ks[i + 1]
            u = ease((t - a[0]) / (b[0] - a[0]))
            cx, cy = a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u
            vw = math.exp(math.log(a[3]) + (math.log(b[3]) - math.log(a[3])) * u)
        # gentle handheld drift
        cx += vw * 0.006 * (math.sin(t * 0.37) + 0.5 * math.sin(t * 0.83 + 1.3))
        cy += vw * 0.005 * (math.sin(t * 0.29 + 2.1) + 0.5 * math.sin(t * 0.71))
        roll = 0.0035 * math.sin(t * 0.23 + 0.4)
        for t0, d, amp in self.shakes:
            if t0 <= t < t0 + d:
                f = (1 - (t - t0) / d) ** 2
                cx += vw * amp * f * math.sin(t * 91)
                cy += vw * amp * f * math.sin(t * 77 + 1)
        return cx, cy, vw, roll

    def M(self, t):
        cx, cy, vw, roll = self.at(t)
        s = self.W / vw
        cs, sn = math.cos(-roll) * s, math.sin(-roll) * s
        return np.array([[cs, -sn, self.W / 2 - (cs * cx - sn * cy)],
                         [sn, cs, self.H / 2 - (sn * cx + cs * cy)]]), s


# ---------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, W, H, fps, board_w, board_h, board_tex):
        self.W, self.H, self.fps = W, H, fps
        self.S = H / 480.0
        self.bw, self.bh = board_w, board_h
        self.tex = pyramid(board_tex, 7)
        self.tex_scale = board_w / board_tex.shape[1]
        self.sprites, self.highlights, self.strings, self.screen_layers = [], [], [], []
        self.camera = None
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx / W - 0.5) * 1.15) ** 2 + ((yy / H - 0.5) * 1.35) ** 2)
        self.vignette = np.clip(1.0 - 0.62 * np.clip(r - 0.28, 0, 1) ** 1.6, 0, 1)[..., None].astype(np.float32)
        rng = np.random.default_rng(11)
        self.grain = [cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.6 * self.S)[..., None]
                      for _ in range(8)]
        x = np.arange(256, dtype=np.float32) / 255
        curve = x + 0.06 * np.sin(np.pi * x) * (x - 0.35)  # gentle S-curve
        self.lut = [np.clip((curve * g + o) * 255, 0, 255).astype(np.uint8)
                    for g, o in ((1.04, 0.012), (1.0, 0.004), (0.94, 0.018))]  # warm highlights, lifted blue shadows

    def add(self, sp):
        self.sprites.append(sp)
        return sp

    # -- blitting
    def blit(self, frame, src_levels, M, alpha, k_total):
        L = 0
        if k_total < 1:
            L = min(len(src_levels) - 1, int(math.floor(math.log2(1 / k_total))))
        src = src_levels[L]
        ML = M.copy()
        ML[:, :2] *= 2 ** L
        h, w = src.shape[:2]
        pts = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float64) @ ML.T
        x0, y0 = np.floor(pts.min(0)).astype(int)
        x1, y1 = np.ceil(pts.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, self.W), min(y1, self.H)
        if x1 <= x0 or y1 <= y0:
            return
        MR = ML.copy()
        MR[0, 2] -= x0
        MR[1, 2] -= y0
        out = cv2.warpAffine(src, MR, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                             borderValue=(0, 0, 0, 0))
        a = out[..., 3:4].astype(np.float32) * (alpha / 255.0)
        roi = frame[y0:y1, x0:x1]
        roi[:] = roi * (1 - a) + out[..., :3].astype(np.float32) * a

    def render(self, t):
        W, H = self.W, self.H
        Mc, sc = self.camera.M(t)
        # board
        Mb = Mc.copy()
        Mb[:, :2] *= self.tex_scale
        kb = sc * self.tex_scale
        L = 0 if kb >= 1 else min(len(self.tex) - 1, int(math.floor(math.log2(1 / kb))))
        Mb[:, :2] *= 2 ** L
        frame = cv2.warpAffine(self.tex[L], Mb, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        # sprites
        for sp in sorted(self.sprites, key=lambda s: s.z):
            if not sp.visible(t):
                continue
            if sp.dynamic:
                key, rgba = sp.dynamic(t)
                if key not in sp._cache:
                    sp._cache = {key: pyramid(rgba)}
                levels = sp._cache[key]
            else:
                levels = sp.levels
            Mw, a = sp.M_world(t)
            M = (mat3(Mc) @ mat3(Mw))[:2]
            self.blit(frame, levels, M, a * sp.alpha, sp.k * sc)
        # highlights
        for hl in self.highlights:
            if t >= hl.t0 and hl.s.visible(t):
                self.draw_highlight(frame, hl, t, Mc, sc)
        # strings + pins
        pins = []
        for st in self.strings:
            if t >= st.t0:
                self.draw_string(frame, st, t, Mc, sc, pins)
        for sp in self.sprites:
            if sp.pin and t >= sp.t_in + sp.dur * 0.8 and sp.visible(t):
                p = Mc @ np.append(sp.world_pt(0.5, -0.02), 1)
                pins.append(p)
        for p in pins:
            self.draw_pin(frame, p, sc)
        for layer in self.screen_layers:
            frame = layer(t, frame)
        return self.post(frame, t)

    def to_screen(self, Mc, sp, u, v):
        return Mc @ np.append(sp.world_pt(u, v), 1)

    def draw_highlight(self, frame, hl, t, Mc, sc):
        p = ease((t - hl.t0) / hl.dur)
        fade = 1.0 if hl.t_out is None else 1 - ease((t - hl.t_out) / 0.5)
        if fade <= 0:
            return
        x0, y0, x1, y1 = hl.box
        sp = hl.s
        P = lambda u, v: self.to_screen(Mc, sp, u, v)
        S = self.S
        lw = max(1, int(round(2.4 * S * hl.width)))
        if hl.kind == 'marker':
            xe = x0 + (x1 - x0) * p
            poly = np.array([P(x0, y0), P(xe, y0), P(xe, y1), P(x0, y1)], np.float32)
            m = np.zeros((self.H, self.W), np.float32)
            cv2.fillConvexPoly(m, (poly * 16).astype(np.int32), 1.0, lineType=cv2.LINE_AA, shift=4)
            col = np.array(hl.color, np.float32) / 255
            a = (m * 0.55 * fade)[..., None]
            frame[:] = frame * (1 - a + a * col)
        elif hl.kind in ('underline', 'bar'):
            yy = y1 + 0.04 * (y1 - y0) if hl.kind == 'underline' else (y0 + y1) / 2
            n = 24
            pts = [P(x0 + (x1 - x0) * p * i / n, yy + (0.06 * (y1 - y0) * math.sin(i * 0.5 + hl.seed) if hl.kind == 'underline' else 0))
                   for i in range(n + 1)]
            w = lw if hl.kind == 'underline' else max(2, int(round((y1 - y0) * sp.h * sc * 0.5)))
            self.poly(frame, pts, hl.color, w, fade)
        elif hl.kind == 'circle':
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            rx, ry = (x1 - x0) / 2 * 1.12 + 0.012, (y1 - y0) / 2 * 1.5 + 0.012
            n = 64
            tot = 1.12 * p
            pts = []
            for i in range(int(n * tot) + 1):
                a = -2.2 + 2 * math.pi * i / n
                wob = 1 + 0.04 * math.sin(i * 0.37 + hl.seed) + 0.05 * i / n
                pts.append(P(cx + rx * wob * math.cos(a), cy + ry * wob * math.sin(a)))
            if len(pts) > 1:
                self.poly(frame, pts, hl.color, lw, fade)
        elif hl.kind == 'box':
            c = [P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1), P(x0, y0)]
            self.poly(frame, c, hl.color, lw, fade * p)

    def poly(self, frame, pts, color, lw, alpha=1.0):
        pts = (np.array(pts, np.float32) * 16).astype(np.int32)
        if alpha >= 0.999:
            cv2.polylines(frame, [pts], False, tuple(float(c) for c in color), lw, cv2.LINE_AA, shift=4)
        else:
            m = np.zeros((self.H, self.W), np.float32)
            cv2.polylines(m, [pts], False, 1.0, lw, cv2.LINE_AA, shift=4)
            a = (m * alpha)[..., None]
            frame[:] = frame * (1 - a) + np.array(color, np.float32) * a

    def endpoint(self, e):
        if isinstance(e, tuple) and isinstance(e[0], Sprite):
            return e[0].world_pt(*e[1:])
        return np.array(e, np.float64)

    def draw_string(self, frame, st, t, Mc, sc, pins):
        a, b = self.endpoint(st.a), self.endpoint(st.b)
        p = ease((t - st.t0) / st.dur)
        d = np.linalg.norm(b - a)
        mid = (a + b) / 2 + np.array([0, d * st.sag])
        n = 40
        pts = []
        for i in range(int(n * p) + 1):
            u = i / n
            q = (1 - u) ** 2 * a + 2 * (1 - u) * u * mid + u * u * b
            pts.append(Mc @ np.append(q, 1))
        if len(pts) < 2:
            return
        lw = max(1, int(round(max(1.3 * self.S, 7 * sc))))
        sh = [pp + np.array([1.5, 2.5]) * self.S for pp in pts]
        self.poly(frame, sh, (15, 10, 8), lw + 1, 0.45)
        self.poly(frame, pts, st.color, lw)
        pins.append(pts[0])
        if p >= 1:
            pins.append(pts[-1])

    def draw_pin(self, frame, p, sc):
        r = max(2.2 * self.S, 13 * sc)
        c = (int(p[0] * 16), int(p[1] * 16))
        R = lambda k: int(r * k * 16)
        cv2.circle(frame, (c[0] + R(0.35), c[1] + R(0.45)), R(1.0), (20, 14, 10), -1, cv2.LINE_AA, 4)
        cv2.circle(frame, c, R(1.0), (150, 22, 20), -1, cv2.LINE_AA, 4)
        cv2.circle(frame, (c[0] - R(0.3), c[1] - R(0.3)), R(0.35), (235, 140, 130), -1, cv2.LINE_AA, 4)

    def post(self, frame, t):
        fi = int(t * self.fps)
        flick = 1.0 + 0.012 * math.sin(t * 13.1) + 0.008 * math.sin(t * 29.7 + 1)
        frame = frame * self.vignette * flick + self.grain[fi % len(self.grain)] * (5.5 * min(1.0, self.S))
        out = np.clip(frame, 0, 255).astype(np.uint8)
        for c in range(3):
            out[..., c] = cv2.LUT(out[..., c], self.lut[c])
        return out


# ---------------------------------------------------------------- screen-space text
_tcache = {}


def text_rgba(lines, shadow=True, key=None):
    """lines: list of (text, fontkey, px, (r,g,b)); returns premultiplied-ready RGBA np array."""
    k = key or repr(lines)
    if k in _tcache:
        return _tcache[k]
    fs = [(t, (fk, px), col) for t, fk, px, col in lines]
    bbs = [tbox(t, *f) for t, f, _ in fs]
    W = max(b[2] - b[0] for b in bbs) + 40
    lh = [b[3] - b[1] + int(f[1] * 0.38) for b, (_, f, _) in zip(bbs, fs)]
    H = sum(lh) + 40
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 20
    for (t, f, col), b, l in zip(fs, bbs, lh):
        tdraw(d, (W - (b[2] - b[0])) // 2, y, t, f[0], f[1], col + (255,))
        y += l
    a = np.asarray(im).copy()
    if shadow:  # black soft shadow under the text
        ta = a[..., 3:4].astype(np.float32) / 255
        sa = np.clip(cv2.GaussianBlur(ta[..., 0], (0, 0), max(2, lines[0][2] * 0.08)) * 1.6, 0, 0.9)[..., None]
        oa = ta + sa * (1 - ta)
        rgb = a[..., :3].astype(np.float32) * ta / np.maximum(oa, 1e-4)
        a = np.concatenate([rgb, oa * 255], axis=2).clip(0, 255).astype(np.uint8)
    _tcache[k] = a
    return a


def overlay_text(frame, rgba, cx, cy, alpha, scale=1.0, anchor='center'):
    if alpha <= 0.003:
        return frame
    H, W = frame.shape[:2]
    if scale != 1.0:
        rgba = cv2.resize(rgba, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    h, w = rgba.shape[:2]
    x0 = int(cx - w / 2) if anchor == 'center' else int(cx)
    y0 = int(cy - h / 2)
    sx0, sy0 = max(0, -x0), max(0, -y0)
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(W, x0 + w), min(H, y0 + h)
    if x1c <= x0c or y1c <= y0c:
        return frame
    src = rgba[sy0:sy0 + (y1c - y0c), sx0:sx0 + (x1c - x0c)].astype(np.float32)
    a = src[..., 3:4] / 255 * alpha
    roi = frame[y0c:y1c, x0c:x1c]
    roi[:] = roi * (1 - a) + src[..., :3] * a
    return frame
