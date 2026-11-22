"""Render the documentary (video only) directly at the target resolution.

  python3 scripts/render.py --res 480                 # full film, 854x480 @24
  python3 scripts/render.py --res 720                 # same project at 1280x720
  python3 scripts/render.py --res 480 --t0 20 --t1 34 --out build/preview.mp4

Frames are split across worker processes; each pipes raw RGB into its own
ffmpeg (libx264) segment, then segments are concatenated losslessly.
"""
import argparse, os, subprocess, sys, time, json
from multiprocessing import Process

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
RES = {'480': (854, 480), '720': (1280, 720)}


def worker(k, f0, f1, W, H, fps, seg, preset, crf):
    import project
    R = project.build(W, H, fps)
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
           '-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-pix_fmt', 'yuv420p', '-g', str(fps * 2),
           '-threads', '1', seg]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(f0, f1):
        p.stdin.write(R.render(f / fps).tobytes())
        if (f - f0) % 120 == 0:
            print(f'[w{k}] frame {f - f0}/{f1 - f0}  {(f - f0) / max(1e-3, time.time() - t0):.1f} fps', flush=True)
    p.stdin.close(); p.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--res', default='480', choices=RES)
    ap.add_argument('--fps', type=int, default=24)
    ap.add_argument('--t0', type=float, default=0.0)
    ap.add_argument('--t1', type=float, default=None)
    ap.add_argument('--workers', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--preset', default='veryfast')
    ap.add_argument('--crf', type=int, default=27)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    import project
    W, H = RES[a.res]
    t1 = a.t1 if a.t1 is not None else project.DURATION
    f0, f1 = int(round(a.t0 * a.fps)), int(round(t1 * a.fps))
    out = a.out or os.path.join(ROOT, 'build', f'video_{H}p.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    segdir = os.path.join(ROOT, 'build', f'seg_{H}')
    os.makedirs(segdir, exist_ok=True)
    n = max(1, min(a.workers, (f1 - f0) // 24))
    step = (f1 - f0 + n - 1) // n
    jobs, segs = [], []
    t = time.time()
    for k in range(n):
        s0, s1 = f0 + k * step, min(f1, f0 + (k + 1) * step)
        seg = os.path.join(segdir, f'seg_{k:02d}.mp4'); segs.append(seg)
        p = Process(target=worker, args=(k, s0, s1, W, H, a.fps, seg, a.preset, a.crf)); p.start(); jobs.append(p)
    for p in jobs:
        p.join()
        if p.exitcode:
            sys.exit(f'worker failed ({p.exitcode})')
    lst = os.path.join(segdir, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{s}'\n" for s in segs))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out], check=True)
    # export SFX cue sheet for the sound bed
    project.SFX.clear(); project.build(W, H, a.fps)
    json.dump(sorted(project.SFX), open(os.path.join(ROOT, 'timing', 'sfx_cues.json'), 'w'))
    print(f'done {out}  {f1 - f0} frames in {time.time() - t:.1f}s')


if __name__ == '__main__':
    main()
