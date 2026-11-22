"""C.S. No. 51 — THE LAND LEASE THAT EXPIRED IN 1973.

Board layout + narration-synced timeline. All times (seconds) are taken from
timing/chunks.json (pause-based alignment of the supplied narration WAV).
"""
import json, os, math
import numpy as np
from PIL import Image
from board_engine import (Renderer, Sprite, Highlight, String, Camera, make_card, make_tag, make_stamp, cork_board,
                          text_rgba, overlay_text, ease, clamp01)
from vintage_engine import make_map, Vintage1874, Calendar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = lambda p: os.path.join(ROOT, 'assets', p)
BOARD_W, BOARD_H = 6400, 3400
DURATION = 145.04
SFX = []  # (t, kind) cues consumed by sound_bed.py


def cue(t, kind):
    SFX.append((round(t, 3), kind))


def build(W, H, fps):
    S = H / 480
    man = {e['asset']: e for e in json.load(open(A('manifest.json')))}
    R = Renderer(W, H, fps, BOARD_W, BOARD_H, cork_board(BOARD_W // 2, BOARD_H // 2))
    HL = {}

    def card(name, x, y, w, t_in, rot=0, z=1, pin=True, anim='drop', paper=(244, 238, 224), seed=0):
        rgba, content = make_card(Image.open(A(f'crops/{name}.png')), paper=paper, seed=seed)
        sp = R.add(Sprite(name, rgba, content, x, y, w, rot, t_in, anim, pin=pin, z=z))
        HL[name] = {h['name']: h['box'] for h in man[f'crops/{name}.png']['highlights']}
        cue(t_in, 'paper')
        return sp

    def tag(name, lines, x, y, w, t_in, rot=0, z=3, pin=False, anim='drop', paper=(238, 228, 204), seed=1, sfx='type'):
        rgba, content = make_tag(lines, paper=paper, seed=seed)
        sp = R.add(Sprite(name, rgba, content, x, y, w, rot, t_in, anim, pin=pin, z=z, dur=0.5))
        cue(t_in, sfx)
        return sp

    def hl(sp, key, t0, kind='marker', dur=0.8, **kw):
        box = HL[sp.name][key] if isinstance(key, str) else key
        R.highlights.append(Highlight(sp, box, t0, kind, dur, **kw))
        cue(t0, 'marker' if kind == 'marker' else 'pen')

    def year_tag(y, x, yy, t_in, rot):
        return tag(f'yr{y}', [(str(y), 'serif_b', 120, (150, 20, 20))], x, yy, 250, t_in, rot, z=5, pin=True,
                   paper=(246, 240, 226), seed=y)

    # ---------------- Row 1: map, property card, timeline, calendar, collector report
    mp, (mx, my) = make_map()
    mp_rgba, mp_c = make_card(Image.fromarray(mp), border=0.012, paper=(214, 196, 156))
    MAP = R.add(Sprite('map', mp_rgba, mp_c, 100, 100, 1800, -1.0, -10, 'fade', pin=False, z=0))
    mk = MAP.world_pt(mx, my)
    marker = tag('cs51', [('C.S. No. 51', 'serif_b', 64, (150, 20, 20)), ('BYCULLA DIVISION', 'type_b', 34, None)],
                 mk[0] + 40, mk[1] - 150, 330, 4.9, rot=-3, pin=True)
    area = tag('area', [('58.53 sq. m', 'type_b', 44, None), ('(70 sq. yds)', 'type', 30, None)],
               mk[0] + 60, mk[1] + 40, 250, 6.4, rot=2)

    def map_pulse(t, frame):  # red location pulse on the map
        if 2.2 <= t <= 16.6:
            Mc, sc = R.camera.M(t)
            p = Mc @ np.append(mk, 1)
            import cv2
            a = clamp01((t - 2.2) / 0.5) * (1 - clamp01((t - 16.0) / 0.6))
            r0 = 9 * sc
            cv2.circle(frame, (int(p[0] * 16), int(p[1] * 16)), int(max(3 * S, r0) * 16), (190, 20, 20), -1, cv2.LINE_AA, 4)
            for k in range(2):
                ph = ((t * 0.7 + k * 0.5) % 1.0)
                rr = max(3 * S, r0) * (1 + 5 * ph)
                m = np.zeros(frame.shape[:2], np.float32)
                cv2.circle(m, (int(p[0] * 16), int(p[1] * 16)), int(rr * 16), 1.0, max(1, int(2 * S)), cv2.LINE_AA, 4)
                al = (m * a * (1 - ph))[..., None]
                frame[:] = frame * (1 - al) + np.array([210, 30, 30], np.float32) * al
        return frame

    cue(0.0, 'clock_start'); cue(15.8, 'clock_stop')

    PRC = card('prc_card', 2050, 140, 1000, 20.3, rot=-0.8, z=2)
    OLD = card('prc_certified', 3110, 560, 700, 20.9, rot=5, z=1, pin=False, seed=2)
    y1874 = year_tag(1874, 1960, 55, 20.8, -6)
    lease_tag = tag('lease99', [('GOVERNMENT LEASE · 99 YEARS', 'type_b', 64, None),
                                ('1 MAY 1874 — 30 APRIL 1973', 'type', 44, (150, 20, 20))], 2100, 1185, 900, 26.4)
    rent_tag = tag('rent', [('GROUND RENT  Rs 3-4-6', 'type_b', 44, None), ('(3 rupees · 4 annas · 6 pies)', 'type', 30, None)],
                   2600, 600, 480, 31.0, rot=-4, z=4)
    hl(PRC, 'lease', 24.2, 'marker', 1.2)
    hl(PRC, 'lease', 25.6, 'circle', 0.9)
    hl(PRC, 'rent', 30.0, 'circle', 0.8)
    R.strings.append(String((marker, 0.5, -0.02), (PRC, 0.5, -0.02), 20.6, 1.4))

    # timeline tape 1874 -> 1973
    import vintage_engine as ve
    tape_w = 3000
    tp = np.array(Image.new('RGBA', (tape_w, 150), (236, 226, 200, 255)))
    from PIL import ImageDraw
    im = Image.fromarray(tp); d = ImageDraw.Draw(im)
    from board_engine import font
    for yr in range(1874, 1974, 1):
        x = 120 + (yr - 1874) / 99 * (tape_w - 240)
        big = (yr - 1874) % 10 == 0 or yr == 1973
        d.line([(x, 0), (x, 60 if big else 28)], fill=(60, 50, 40), width=4 if big else 2)
        if big:
            f = font('type_b', 40)
            s = str(yr)
            d.text((x - f.getlength(s) / 2, 74), s, font=f, fill=(150, 20, 20) if yr in (1874, 1973) else (50, 44, 38))
    TAPE = R.add(Sprite('tape', np.asarray(im), (0, 0, tape_w, 150), 2100, 1360, 2400, 0, 34.9, 'fade', pin=False, z=1))
    R.highlights.append(Highlight(TAPE, (120 / tape_w, 0.05, 1 - 120 / tape_w, 0.22), 35.8, 'bar', 3.4, color=(196, 28, 26)))
    cue(35.8, 'tick_run')

    CAL = Calendar(35.8, 39.2)
    cal = R.add(Sprite('calendar', CAL.frame(('final',)), CAL.content, 3950, 170, 520, -2, 35.4, 'drop', pin=True, z=2))
    cal.dynamic = CAL
    cue(39.2, 'flip')
    y1973 = year_tag(1973, 3820, 60, 39.3, 5)
    st_rgba, st_c = make_stamp(['ORIGINAL LEASE', 'TERM EXPIRED'], px=130)
    STAMP = R.add(Sprite('stamp', st_rgba, st_c, 3840, 735, 760, -6, 40.3, 'stamp', dur=0.35, pin=False, z=6))
    cue(40.3, 'stamp')
    R.strings.append(String((y1874, 0.5, -0.02), (y1973, 0.5, -0.02), 39.4, 1.2, sag=0.12))
    R.strings.append(String((PRC, 0.98, 0.2), (cal, 0.02, 0.1), 38.6, 1.0))

    CH = card('collector_head', 4620, 110, 1500, 41.4, rot=0.6, z=2)
    CP = card('collector_para', 4560, 520, 1620, 43.4, rot=-0.5, z=3)
    ctag = tag('ctag', [('COLLECTOR, MUMBAI CITY · SITE INSPECTION REPORT', 'type_b', 46, None),
                        ('dated 30.09.2024 · copy supplied under RTI Act, 2005', 'type', 36, None)], 4640, 930, 1400, 44.3)
    hl(CH, 'date', 42.8, 'circle', 0.8)
    hl(CP, 'from1874', 45.3, 'marker', 1.0)
    hl(CP, 'expired', 47.4, 'marker', 1.0)
    hl(CP, 'expired', 48.5, 'underline', 0.7)
    R.strings.append(String((cal, 0.98, 0.15), (CH, 0.03, 0.2), 41.6, 0.9))

    # ---------------- Row 3 right: the legal question
    lg = tag('legal_head', [('LEASE TERM EXPIRY', 'type_b', 60, None), ('≠', 'sans_b', 70, (150, 20, 20)),
                            ('AUTOMATIC ILLEGALITY', 'type_b', 60, None)], 5050, 1640, 1100, 51.6, rot=-1, pin=True)
    c1 = tag('q_renew', [('RENEWAL ?', 'type_b', 64, (150, 20, 20))], 4990, 2120, 390, 58.4, rot=-3, pin=True, paper=(246, 242, 232))
    c2 = tag('q_regrant', [('REGRANT ?', 'type_b', 64, (150, 20, 20))], 5420, 2140, 390, 59.4, rot=2, pin=True, paper=(246, 242, 232))
    c3 = tag('q_perm', [('COLLECTOR', 'type_b', 58, (150, 20, 20)), ('PERMISSION ?', 'type_b', 58, (150, 20, 20))],
             5850, 2100, 420, 60.6, rot=-2, pin=True, paper=(246, 242, 232))
    q = tag('q_record', [('IS ANY RENEWAL ON RECORD?', 'type_b', 70, None),
                         ('क्या कोई renewal record पर मौजूद है?', 'deva_b', 56, (150, 20, 20))], 5000, 2520, 1250, 64.2, rot=1, pin=True)
    hl(q, (0.02, 0.05, 0.98, 0.95), 65.4, 'circle', 0.9)
    R.strings.append(String((CP, 0.5, 1.0), (lg, 0.5, -0.02), 51.8, 1.0))
    for c in (c1, c2, c3):
        R.strings.append(String((lg, 0.5, 1.0), (c, 0.5, -0.02), c.t_in + 0.1, 0.6, sag=0.03))

    # ---------------- 2008 Deed of Conveyance
    y2008 = year_tag(2008, 3180, 1520, 70.6, -4)
    T8 = card('d08_title', 3250, 1690, 1300, 70.7, rot=-0.6, z=2)
    N8 = card('d08_regno', 4640, 1650, 320, 74.2, rot=4, z=3)
    P8 = card('d08_purchaser', 3250, 1960, 1300, 78.1, rot=0.5, z=2)
    C8 = card('d08_consid', 3250, 2350, 1300, 83.1, rot=-0.4, z=2)
    PG8 = card('d08_page', 4640, 2000, 330, 71.6, rot=6, z=1, pin=True, seed=5)
    t8 = tag('t2008', [('16 MAY 2008 · DEED OF CONVEYANCE', 'type_b', 56, None),
                       ('Regd. BBE-1/5162/2008 · Rs 2,00,000', 'type', 44, (150, 20, 20)),
                       ("holder's heirs  →  M/s Supreme India Constructions", 'type', 40, None)], 3280, 2830, 1240, 85.4)
    hl(T8, 'date', 72.2, 'marker', 1.0)
    hl(N8, 'num', 75.6, 'circle', 0.8)
    hl(P8, 'firm', 80.0, 'marker', 1.1)
    hl(C8, 'rs', 84.0, 'marker', 1.0)
    R.strings.append(String((y1973, 0.5, -0.02), (y2008, 0.5, -0.02), 71.0, 1.4, sag=0.05))
    R.strings.append(String((q, 0.0, 0.5), (N8, 1.0, 0.3), 69.4, 1.0))

    # ---------------- 2021 Deed of Assignment
    y2021 = year_tag(2021, 1570, 1505, 89.0, 5)
    IX = card('ix_3671', 1650, 1680, 1450, 89.4, rot=0.5, z=2)
    T21 = card('d21_title', 1650, 2120, 1450, 95.0, rot=-0.5, z=2)
    P21 = card('d21_parties', 1650, 2420, 1450, 97.0, rot=0.4, z=2)
    RC = card('d21_recital', 1650, 2700, 1450, 102.5, rot=-0.4, z=3)
    t21 = tag('t2021', [('3 MARCH 2021 · DEED OF ASSIGNMENT · 3671/2021', 'type_b', 50, None),
                        ('Supreme India Constructions  →  Golden Realty', 'type', 44, (150, 20, 20))], 1680, 3215, 1380, 99.4)
    hl(IX, 'type', 91.0, 'marker', 0.9)
    hl(IX, 'docno', 92.4, 'circle', 0.8)
    hl(IX, 'dates', 93.6, 'marker', 0.9)
    hl(T21, 'date', 96.0, 'marker', 0.9)
    hl(P21, 'assignor', 98.4, 'marker', 1.0)
    hl(P21, 'assignee', 100.6, 'marker', 1.0)
    hl(RC, 'leasehold', 105.8, 'marker', 1.2)
    hl(RC, 'expired', 108.2, 'marker', 0.9)
    hl(RC, 'expired', 109.0, 'underline', 0.6)
    R.strings.append(String((y2008, 0.5, -0.02), (y2021, 0.5, -0.02), 89.2, 1.4, sag=0.06))
    R.strings.append(String((RC, 1.0, 0.25), (PRC, 1.0, 0.66), 106.6, 1.2, sag=0.04))

    # ---------------- 2021 tenancy-related registrations (13 Index-II extracts)
    import random
    rr = random.Random(5)
    TEN = []
    for i in range(13):
        col, row = i % 3, i // 3
        TEN.append(card(f'ten_{i + 1:02d}', 120 + col * 470, 1660 + row * 160, 440, 110.9 + i * 0.42, rot=rr.uniform(-3, 3),
                        z=2 + i % 2, seed=i))
    tt = tag('tten', [('2021 · 13 REGISTERED INDEX-II RECORDS', 'type_b', 50, None),
                      ('tenancy-related documents · C.T.S. 51 Byculla', 'type', 40, (150, 20, 20))], 160, 2540, 1300, 116.6)
    R.strings.append(String((y2021, 0.5, -0.02), (TEN[1], 0.5, -0.02), 111.4, 1.0, sag=0.05))

    # ---------------- back to the property card: still the 1938 holder (signed 30.07.2025)
    y2025 = year_tag(2025, 2930, 1060, 119.5, 4)
    hl(PRC, 'signed', 120.7, 'marker', 1.0)
    hl(PRC, 'holder', 122.4, 'marker', 0.9)
    hl(PRC, 'gift1938', 123.3, 'underline', 0.8)
    R.strings.append(String((y2021, 0.5, -0.02), (y2025, 0.5, -0.02), 119.7, 1.3, sag=0.05))

    rt = tag('reg_title', [('REGISTRATION  ≠  TITLE', 'type_b', 84, (150, 20, 20)),
                           ('Sub-Registrar के यहाँ registration अपने आप', 'deva_b', 50, None),
                           ('valid legal title या Government permission का सबूत नहीं', 'deva_b', 50, None)],
             160, 2800, 1350, 126.2, rot=-1, pin=True, z=4)
    R.strings.append(String((rt, 0.98, 0.3), (IX, 0.0, 0.5), 126.8, 1.0))

    # ---------------- camera (t, cx, cy, view_width)
    def at(sp, u, v):
        p = sp.world_pt(u, v)
        return p[0], p[1]

    lx, ly = at(PRC, 0.45, 0.66)
    rx_, ry_ = at(PRC, 0.35, 0.52)
    hx, hy = at(PRC, 0.42, 0.86)
    sx_, sy_ = at(PRC, 0.40, 0.95)
    ex, ey = at(CP, 0.45, 0.5)
    K = [
        (0.0, 1000, 760, 1950), (3.2, mk[0] + 60, mk[1] - 10, 1250), (11.8, mk[0] + 90, mk[1] - 30, 640),
        (15.9, mk[0] + 90, mk[1] - 30, 540), (20.3, 2560, 640, 1250), (21.4, 2560, 640, 1180),
        (23.6, lx, ly, 760), (28.4, lx + 40, ly + 30, 720), (30.0, rx_, ry_ + 20, 760), (33.6, 2700, 950, 1150),
        (35.7, 2250, 1380, 1000), (39.1, 4300, 1300, 1000), (39.9, 4210, 640, 1020), (41.3, 4230, 640, 980),
        (42.6, 5370, 300, 1500), (44.9, 5380, 720, 1550), (47.0, ex + 60, ey, 1050), (50.7, ex + 80, ey + 20, 1100),
        (52.7, 5620, 1900, 1450), (57.6, 5620, 2150, 1450), (63.4, 5620, 2380, 1450), (66.6, 5620, 2480, 1350),
        (70.1, 3900, 1800, 1500), (72.9, 3800, 1790, 1150), (74.7, 4790, 1745, 720), (77.6, 4790, 1745, 700),
        (78.9, 3900, 2140, 1420), (82.7, 3920, 2140, 1380), (83.9, 3900, 2560, 1420), (86.1, 3900, 2700, 1800),
        (88.0, 3900, 2700, 1850), (90.6, 2200, 1850, 1100), (91.9, 2250, 1840, 1050), (92.6, 2640, 1790, 980), (93.3, 2640, 1790, 980), (94.2, 2260, 1930, 1050), (94.9, 2300, 1930, 1150), (95.7, 2380, 2240, 1600),
        (97.6, 2380, 2530, 1600), (101.7, 2380, 2530, 1550), (103.3, 2380, 2940, 1600), (107.2, 2520, 3010, 1250),
        (109.9, 2520, 3010, 1250), (111.7, 850, 2120, 1650), (117.6, 860, 2280, 1750), (119.1, 860, 2280, 1750),
        (120.9, sx_, sy_, 1150), (122.4, hx, hy, 900), (125.0, hx, hy, 960), (127.1, 850, 3010, 1600),
        (133.8, 860, 3000, 1500), (138.6, 3200, 1720, 6700), (145.1, 3200, 1720, 6900)]
    R.camera = Camera(K, W, H)
    R.camera.shakes.append((40.32, 0.45, 0.006))
    for t in (20.3, 35.6, 42.5, 52.6, 70.0, 89.9, 111.5, 120.8, 127.0, 134.5):
        cue(t, 'whoosh')

    # ---------------- screen layers: map pulse, vintage 1874, captions, finale
    R.screen_layers.append(map_pulse)
    R.screen_layers.append(Vintage1874(W, H, 15.7, 21.2))
    cue(15.9, 'vintage')

    def cap(text, t0, t1, deva=False):
        img = text_rgba([(text, 'sans', int(12.5 * S), (236, 228, 210))], shadow=False)
        bg = np.zeros((img.shape[0] - int(18), img.shape[1] + int(10 * S), 4), np.uint8)
        bg[..., 3] = 150
        bg[:, int(5 * S):int(5 * S) + img.shape[1]][..., :3] = 0
        pad = (img.shape[0] - bg.shape[0]) // 2
        al = img[pad:pad + bg.shape[0], :, 3:4].astype(np.float32) / 255
        reg = bg[:, int(5 * S):int(5 * S) + img.shape[1]]
        reg[..., :3] = (img[pad:pad + bg.shape[0], :, :3] * al).astype(np.uint8)
        reg[..., 3] = np.maximum(reg[..., 3], (al[..., 0] * 255).astype(np.uint8))
        return (bg, t0, t1)

    CAPS = [cap('ILLUSTRATIVE MAP · NOT TO SCALE', 0.8, 15.4),
            cap('SOURCE: Property Card, C.S. 51 Byculla (Mahabhulekh) · digitally signed 30.07.2025', 21.4, 34.8),
            cap('SOURCE: Collector Mumbai City · Site Inspection Report dt. 30.09.2024 (RTI copy)', 42.4, 50.9),
            cap('SOURCE: Deed of Conveyance dt. 16.05.2008 · Regd. BBE-1/5162/2008 (certified copy)', 70.4, 87.8),
            cap('SOURCE: Index-II, Doc. 3671/2021 · Jt. Sub-Registrar Mumbai City-4', 89.8, 101.9),
            cap('SOURCE: Deed of Assignment 3671/2021 · recital (i)', 102.4, 110.2),
            cap('SOURCE: Index-II eSearch extracts · C.T.S. 51 Byculla · 2021', 111.2, 118.9),
            cap('SOURCE: Property Card (Mahabhulekh) · digitally signed 30.07.2025', 120.2, 125.2)]
    hook = text_rgba([('सरकारी कागज़ात… और एक अहम कानूनी सवाल', 'deva_b', int(19 * S), (240, 232, 214))])
    hb = hook.copy(); hb[..., 3] = np.maximum(hb[..., 3], 120); hb[..., :3] = np.where(hook[..., 3:4] > 0, hook[..., :3], 0); hook = hb
    bug = text_rgba([('AI GEEK', 'sans_b', int(10 * S), (236, 228, 210))], shadow=False)
    t1 = text_rgba([('THE LAND LEASE', 'serif_b', int(40 * S), (240, 232, 214)),
                    ('THAT EXPIRED IN 1973', 'serif_b', int(40 * S), (226, 60, 50))])
    t2 = text_rgba([('WHAT RIGHTS SURVIVED', 'type_b', int(22 * S), (240, 232, 214)),
                    ('THE ORIGINAL LEASE EXPIRY?', 'type_b', int(22 * S), (240, 232, 214)),
                    ('Original lease expire होने के बाद… कौन से rights बचे?', 'deva', int(15 * S), (226, 200, 160))])
    cue(136.4, 'impact'); cue(140.2, 'type')

    def finale(t, frame):
        for img, a0, a1 in CAPS:
            a = min(ease((t - a0) / 0.5), ease((a1 - t) / 0.5))
            if a > 0:
                frame = overlay_text(frame, img, 0, H - 17 * S, a, anchor='left')
        a = min(ease((t - 12.0) / 0.6), ease((15.6 - t) / 0.5))
        if a > 0:
            frame = overlay_text(frame, hook, W / 2, H * 0.80, a)
        frame = overlay_text(frame, bug, W - bug.shape[1] / 2 - 8 * S, 14 * S, 0.55)
        d = ease((t - 135.2) / 2.0) * 0.72
        if d > 0:
            frame *= 1 - d
        a = ease((t - 136.4) / 1.0)
        if a > 0:
            frame = overlay_text(frame, t1, W / 2, H * 0.36, a, scale=1.0 + 0.04 * (1 - ease((t - 136.4) / 3)))
        a = ease((t - 140.2) / 0.9)
        if a > 0:
            frame = overlay_text(frame, t2, W / 2, H * 0.66, a)
        fo = min(ease(t / 1.2), 1 - ease((t - 144.0) / 1.0))
        return frame * fo

    R.screen_layers.append(finale)
    return R
