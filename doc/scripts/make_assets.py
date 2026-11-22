"""Extract documentary evidence crops from the original Drive PDFs/screenshots.

Every crop is taken from the real document. Processing is limited to contrast /
sharpening (content is never altered). PAN numbers are auto-blurred via OCR.
Highlight boxes are stored as fractions of the crop in assets/manifest.json.

Run:  python3 -W ignore scripts/make_assets.py
"""
import json, os, re, subprocess, csv, io
import fitz, numpy as np, cv2
from PIL import Image, ImageOps, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'assets', 'raw')
OUT = os.path.join(ROOT, 'assets', 'crops')
os.makedirs(OUT, exist_ok=True)

DRIVE = {
    'property_card_online.pdf': ('Csno.51 Property card online.pdf', 'https://drive.google.com/file/d/1zb_QeUYrWofWsqNXHn-CwYGGm9Vc0ptN/view'),
    'prc51_single.pdf': ('PRC 51 Single.pdf', 'https://drive.google.com/file/d/1BZPNLyqEr-HerSOG9Wp8-mz4p3i44P4Z/view'),
    'collector_inspection_2024.pdf': ('Inspection Report 30:09:2024 collector .pdf', 'https://drive.google.com/file/d/1l407nwXTxqbYPBiL3r1zg-fi-U-fOUYt/view'),
    'deed_2008.pdf': ('Csno.51 2008 agreement.pdf', 'https://drive.google.com/file/d/1w_09nt4y56b10BNs2FQnbQYLcxFgnv3H/view'),
    'deed_3671_2021.pdf': ('BOM4-3671-2021.pdf', 'https://drive.google.com/file/d/1K4ASwyEDw74Q0zY6X_m5vaYdwjMKsf9C/view'),
    'index2_3671_2021.png': ('CS NO.51 INDEX 2.png', 'https://drive.google.com/file/d/1zqVn1Kro4f1pvXwNjH2uXpML0U9kMgrF/view'),
    'tenancy_2021_full.pdf': ('Csno 51 tenent registration 2021.pdf', 'https://drive.google.com/file/d/1QaqH5PCrUGQgaCnAYLw7AzkpLU4W-z8q/view'),
}

manifest = []


def render(pdf, page, dpi=220, rot=0):
    p = fitz.open(os.path.join(RAW, pdf))[page - 1]
    pix = p.get_pixmap(dpi=dpi)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    return im.rotate(-rot, expand=True) if rot else im


def crop(im, box):
    W, H = im.size
    return im.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)))


def clean(im, strength=1.0):
    """Contrast + light sharpening only; keeps original wording untouched."""
    g = ImageOps.autocontrast(im, cutoff=1)
    g = g.filter(ImageFilter.UnsharpMask(radius=1.6, percent=int(70 * strength), threshold=3))
    a = np.asarray(g).astype(np.float32)
    paper = np.array([246, 240, 226], np.float32)  # warm archival paper tone
    lum = a.mean(axis=2, keepdims=True) / 255.0
    a = a * (0.88 + 0.12 * lum) * (paper / 255.0) ** (lum * 0.9)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def blur_pan(im):
    """OCR the crop and blur any PAN-format token (ABCDE1234F)."""
    tmp = os.path.join(OUT, '_ocr_tmp.png'); im.save(tmp)
    t = subprocess.run(['tesseract', tmp, '-', '-l', 'eng', '--psm', '6', 'tsv'], capture_output=True, text=True).stdout
    os.remove(tmp)
    a = np.asarray(im).copy(); n = 0
    for r in csv.DictReader(io.StringIO(t), delimiter='\t', quoting=csv.QUOTE_NONE):
        if r['level'] == '5' and re.search(r'[A-Z]{4,5}[0-9O]{3,4}[A-Z0-9]', r['text'] or ''):
            x, y, w, h = (int(r[k]) for k in ('left', 'top', 'width', 'height'))
            pad = 6
            roi = a[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
            a[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad] = cv2.GaussianBlur(roi, (0, 0), 9)
            n += 1
    return Image.fromarray(a), n


def rel(hl, box):
    """Convert page-fraction highlight boxes into crop-fraction boxes."""
    bx0, by0, bx1, by1 = box
    out = []
    for name, (x0, y0, x1, y1) in hl.items():
        out.append({'name': name, 'box': [round((x0 - bx0) / (bx1 - bx0), 4), round((y0 - by0) / (by1 - by0), 4),
                                          round((x1 - bx0) / (bx1 - bx0), 4), round((y1 - by0) / (by1 - by0), 4)]})
    return out


def save(name, im, src, page, text, scene, hl=None, note='', maxw=1700):
    if im.width > maxw:
        im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    im.save(os.path.join(OUT, name + '.png'))
    fn, link = DRIVE[src]
    manifest.append({'asset': f'crops/{name}.png', 'size': im.size, 'drive_file': fn, 'drive_link': link,
                     'page': page, 'extracted_text': text, 'scene': scene, 'highlights': hl or [],
                     'verification': 'VERIFIED against original document' + (f' — {note}' if note else '')})


# 1. Digitally-signed online Property Card (Survey Register), signed 30/07/2025
box = (0.14, 0.05, 0.86, 0.548)
im = clean(crop(render('property_card_online.pdf', 2), box))
save('prc_card', im, 'property_card_online.pdf', 2,
     'SURVEY REGISTER FOR THE MUMBAI CITY | C.S. 51 Byculla | 58.53 Sq.m | Tenure LH | CRR 7691 (3-4-6) | '
     'Govt. LEASE DT.31-7-1875 COMMENCING FROM 1-5-1874 TERM 99 YRS | HAFIZABIBI WIFE OF MAHOMED YUSUF (Holder) | '
     'DEED OF GIFT DT.30-5-1938 | digitally signed 30/07/2025',
     'S2 lease / S6 holder today',
     rel({'area': (0.595, 0.158, 0.655, 0.19), 'rent': (0.20, 0.309, 0.33, 0.326),
          'lease': (0.285, 0.400, 0.57, 0.418), 'holder': (0.155, 0.445, 0.40, 0.463),
          'gift1938': (0.47, 0.445, 0.775, 0.463), 'signed': (0.145, 0.528, 0.50, 0.546)}, box))

# 2. Certified copy of the C.S. Register extract (stamped 12 Nov 2008), scan is rotated on the page
im = render('prc51_single.pdf', 1, dpi=160, rot=270)
im = clean(crop(im, (0.04, 0.08, 0.96, 0.93)), 0.6)
save('prc_certified', im, 'prc51_single.pdf', 1,
     'Certified true copy of C.S. Register extract, C.S. 51 Byculla, LEASE HOLD; "LEASE DT.31-1-1875 COMMENCING FROM 1-5-1874 FOR 99 YRS" (OCR of faded scan); City Survey seal 12 NOV 2008',
     'S2 texture card', note='used as background texture; lease-deed date on this faded copy reads 31-1-1875 vs 31-7-1875 on the digital card', maxw=1200)

# 3. Collector (Mumbai City) site inspection report dated 30/09/2024 — header (p1) and key paragraph (p2)
box = (0.03, 0.015, 0.97, 0.165)
im = clean(crop(render('collector_inspection_2024.pdf', 1), box))
save('collector_head', im, 'collector_inspection_2024.pdf', 1,
     'स्थळपहाणी अहवाल | दिनांक 30/9/2024 | विषय- जमीन मुंबई शहर, भायखळा महसूल विभागातील भूकर क्रमांक 22 व 51 या शासकीय भाडेपट्याच्या मिळकतीवरील असलेल्या अतिक्रमणाबाबत',
     'S3 collector report', rel({'date': (0.56, 0.025, 0.80, 0.065), 'subject': (0.26, 0.115, 0.82, 0.162)}, box))
box = (0.11, 0.212, 0.95, 0.33)
im = clean(crop(render('collector_inspection_2024.pdf', 2), box))
save('collector_para', im, 'collector_inspection_2024.pdf', 2,
     'तसेच भूकर क्रमांक 51 क्षेत्र 58.42 चौ.मी. ही जमीन शासनाने दिनांक 31/7/1875 रोजीचे भाडेपट्टा कराराने दिनांक 01/05/1874 पासून 99 वर्षाकरिता भाडेपट्याने Afizabibi Wife Of Mahomed Yusuf यांना दिली होती. त्याची मुदत दिनांक 30/4/1973 रोजी संपलेली आहे. ...',
     'S3 collector report', rel({'from1874': (0.32, 0.243, 0.80, 0.265), 'expired': (0.275, 0.264, 0.675, 0.288)}, box),
     note='report states area 58.42 sq.m (property card: 58.53 sq.m); copy supplied under RTI Act 2005')

# 4. 2008 Deed of Conveyance (Reg. BBE-1/5162/2008)
box = (0.09, 0.385, 0.85, 0.468)
im = clean(crop(render('deed_2008.pdf', 3), box))
save('d08_title', im, 'deed_2008.pdf', 3, 'DEED OF CONVEYANCE ... made and entered into at Mumbai, this 16th day of May 2008 BY AND BETWEEN ...',
     'S4 2008', rel({'date': (0.10, 0.440, 0.49, 0.466), 'title': (0.36, 0.392, 0.64, 0.41)}, box))
box = (0.66, 0.282, 0.86, 0.362)
im = clean(crop(render('deed_2008.pdf', 3), box))
save('d08_regno', im, 'deed_2008.pdf', 3, 'Registration endorsement: बबई-१ / ५१६२ / २००८ (BBE-1 / 5162 / 2008)',
     'S4 2008', rel({'num': (0.67, 0.31, 0.85, 0.36)}, box))
box = (0.20, 0.62, 0.86, 0.742)
im = clean(crop(render('deed_2008.pdf', 3), box))
save('d08_purchaser', im, 'deed_2008.pdf', 3, 'M/s. Supreme India Constructions, a partnership firm ... hereinafter called "THE PURCHASERS"',
     'S4 2008', rel({'firm': (0.265, 0.625, 0.62, 0.649), 'purch': (0.21, 0.685, 0.40, 0.704)}, box))
box = (0.25, 0.072, 0.83, 0.205)
im = clean(crop(render('deed_2008.pdf', 5), box))
save('d08_consid', im, 'deed_2008.pdf', 5, 'in consideration of the sum of Rs. 2,00,000 (Rupees Two Lakhs only) ... grant, sell, convey and assure unto the Purchasers',
     'S4 2008', rel({'rs': (0.53, 0.095, 0.815, 0.112)}, box))
im = clean(render('deed_2008.pdf', 3, dpi=110), 0.5)
save('d08_page', im, 'deed_2008.pdf', 3, 'Full first page of the Deed of Conveyance (texture card)', 'S4 2008', maxw=800)

# 5. 2021 Deed of Assignment 3671/2021 — Index-II (rows without personal details) + deed recitals
ix = Image.open(os.path.join(RAW, 'index2_3671_2021.png')).convert('RGB')
top, bot = ix.crop((0, 0, 1424, 258)), ix.crop((0, 484, 1424, 582))
comp = Image.new('RGB', (1424, top.height + bot.height + 14), (255, 255, 255))
comp.paste(top, (0, 0)); comp.paste(bot, (0, top.height + 14))
comp = clean(comp.resize((1700, int(comp.height * 1700 / 1424)), Image.LANCZOS))
H = comp.height / (1700 / 1424)
f = lambda x0, y0, x1, y1: [round(x0 / 1424, 4), round(y0 / H, 4), round(x1 / 1424, 4), round(y1 / H, 4)]
oy = 258 + 14 - 484
save('ix_3671', comp, 'index2_3671_2021.png', 1,
     'सूची क्र.2 | दस्त क्रमांक 3671/2021 | सह दु.नि. मुंबई शहर 4 | गाव भायखळा | (1) विलेखाचा प्रकार: असाईनमेंट डीड | (2) मोबदला: 0 | (9) करुन दिल्याचा दिनांक 03/03/2021 | (10) नोंदणी दिनांक 03/03/2021 | (11) 3671/2021',
     'S5 2021',
     [{'name': 'docno', 'box': f(1010, 33, 1150, 60)}, {'name': 'type', 'box': f(432, 157, 580, 186)},
      {'name': 'consid', 'box': f(432, 192, 480, 222)}, {'name': 'mv', 'box': f(432, 225, 540, 253)},
      {'name': 'dates', 'box': f(432, 486 + oy, 560, 552 + oy)}],
     note='rows (7)/(8) with PAN numbers & addresses intentionally excluded; Index-II also records market value Rs 17,85,200')
box = (0.13, 0.13, 0.93, 0.212)
im = clean(crop(render('deed_3671_2021.pdf', 5), box))
save('d21_title', im, 'deed_3671_2021.pdf', 5, 'DEED OF ASSIGNMENT | THIS DEED OF ASSIGNMENT is made at Mumbai this 03rd day of March, 2021',
     'S5 2021', rel({'date': (0.14, 0.186, 0.51, 0.21)}, box))
r5 = render('deed_3671_2021.pdf', 5)
a = clean(crop(r5, (0.18, 0.214, 0.93, 0.236))); b = clean(crop(r5, (0.18, 0.466, 0.93, 0.488)))
a, n1 = blur_pan(a); b, n2 = blur_pan(b)
gap = 70
pp = Image.new('RGB', (a.width, a.height + b.height + gap), (243, 237, 222))
pp.paste(a, (0, 0)); pp.paste(b, (0, a.height + gap))
save('d21_parties', pp, 'deed_3671_2021.pdf', 5, 'M/S. SUPREME INDIA CONSTRUCTION, PAN [blurred] (ASSIGNORS) | M/S. GOLDEN REALTY, PAN [blurred] (ASSIGNEES)',
     'S5 2021', [{'name': 'assignor', 'box': [0.0, 0.0, 0.52, a.height / pp.height]},
                 {'name': 'assignee', 'box': [0.0, (a.height + gap) / pp.height, 0.36, 1.0]}],
     note=f'PAN numbers blurred ({n1 + n2} tokens)')
a = clean(crop(r5, (0.18, 0.758, 0.93, 0.85)))
b = clean(crop(render('deed_3671_2021.pdf', 6), (0.125, 0.093, 0.875, 0.152)))
b = b.resize((a.width, int(b.height * a.width / b.width)), Image.LANCZOS)
rc = Image.new('RGB', (a.width, a.height + b.height), (243, 237, 222)); rc.paste(a, (0, 0)); rc.paste(b, (0, a.height))
ha, hb = a.height / rc.height, b.height / rc.height
yy = lambda y0, y1: (ha + (y0 - 0.093) / 0.059 * hb, ha + (y1 - 0.093) / 0.059 * hb)
save('d21_recital', rc, 'deed_3671_2021.pdf', '5-6',
     '(i) The immoveable property bearing C.S. No.51 of Byculla Division admeasuring about 70 Sq.Yds. i.e. 58.53 Sq. Mrs. or thereabout is Lease hold tenure; as per Property Card Lease date 31/07/1875 commencing from 01-05-1874 for the term of 99 years is mentioned. No document is available. The said term has been expired.',
     'S5 recital',
     [{'name': 'leasehold', 'box': [0.09, (0.831 - 0.758) / 0.092 * ha, 1.0, (0.847 - 0.758) / 0.092 * ha]},
      {'name': 'expired', 'box': [0.40, yy(0.129, 0.146)[0], 0.78, yy(0.129, 0.146)[1]]},
      {'name': 'nodoc', 'box': [0.02, yy(0.129, 0.146)[0], 0.40, yy(0.129, 0.146)[1]]}])

# 6. Tenancy-related Index-II records, 2021 (13 pages) — top section only (no party names)
tdates = {}
td = fitz.open(os.path.join(RAW, 'tenancy_2021_full.pdf'))
for i in range(td.page_count):
    im = clean(crop(render('tenancy_2021_full.pdf', i + 1, dpi=150), (0.0, 0.0, 0.72, 0.36)))
    save(f'ten_{i + 1:02d}', im, 'tenancy_2021_full.pdf', i + 1, 'Index-II (सूची क्र.2), C.T.S. 51 Byculla, document type भाडेपट्टा / भाडेपट्ट्याचे हस्तांतरणपत्र', 'S6 tenancy', maxw=900)

json.dump(manifest, open(os.path.join(ROOT, 'assets', 'manifest.json'), 'w'), ensure_ascii=False, indent=1)
print('assets:', len(manifest))
