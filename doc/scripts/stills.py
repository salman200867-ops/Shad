"""Render stills at given times into a contact sheet (quick visual QA)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import project
W, H = (854, 480) if len(sys.argv) < 3 else map(int, sys.argv[2].split('x'))
ts = [float(x) for x in sys.argv[1].split(',')]
t = time.time(); R = project.build(W, H, 24); print('build', round(time.time() - t, 1), 's')
ims = []
for tt in ts:
    t = time.time(); f = R.render(tt); ims.append(Image.fromarray(f)); print(tt, round(time.time() - t, 3), 's')
cols = 3; rows = (len(ims) + cols - 1) // cols
sheet = Image.new('RGB', (cols * W, rows * H))
for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * W, (i // cols) * H))
out = sys.argv[3] if len(sys.argv) > 3 else '/tmp/claude-0/-home-user-Shad/ea989fd8-3081-5594-b3b0-e29bb941db08/scratchpad/stills.jpg'
sheet.save(out, quality=85); print(out)
