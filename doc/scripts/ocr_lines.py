"""Render a PDF page at DPI and print OCR line boxes (fractions of page) for crop/highlight planning."""
import sys,subprocess,csv,io,fitz,collections
pdf,pg,dpi,lang=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
rot=int(sys.argv[5]) if len(sys.argv)>5 else 0
out=sys.argv[6] if len(sys.argv)>6 else '/tmp/claude-0/-home-user-Shad/ea989fd8-3081-5594-b3b0-e29bb941db08/scratchpad/ocrpage.png'
p=fitz.open(pdf)[pg-1]; pix=p.get_pixmap(dpi=dpi)
from PIL import Image
im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples).rotate(-rot,expand=True); im.save(out)
W,H=im.size
t=subprocess.run(['tesseract',out,'-','-l',lang,'--psm','6','tsv'],capture_output=True,text=True).stdout
L=collections.OrderedDict()
for r in csv.DictReader(io.StringIO(t),delimiter='\t',quoting=csv.QUOTE_NONE):
    if r['level']!='5' or not r['text'].strip(): continue
    k=(r['block_num'],r['par_num'],r['line_num']); x,y,w,h=map(int,(r['left'],r['top'],r['width'],r['height']))
    L.setdefault(k,[]).append((x,y,w,h,r['text']))
print(W,H)
for k,ws in L.items():
    x0=min(a[0] for a in ws);y0=min(a[1] for a in ws);x1=max(a[0]+a[2] for a in ws);y1=max(a[1]+a[3] for a in ws)
    print(f"{x0/W:.3f} {y0/H:.3f} {x1/W:.3f} {y1/H:.3f} | {' '.join(a[4] for a in ws)[:110]}")
