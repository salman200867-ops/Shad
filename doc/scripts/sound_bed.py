"""Original synthesized score + sound effects (no third-party audio).

Reads timing/sfx_cues.json (exported by render.py from the same timeline as the
picture) and the narration (for ducking). Writes build/bed.wav (48 kHz stereo).
"""
import json, os, sys, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
DUR = 145.04
rng = np.random.default_rng(42)
N = int(DUR * SR) + SR


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def bp_noise(n, lo, hi):
    x = rng.normal(0, 1, n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def reverb(x, secs=1.6, mix=0.25):
    n = int(secs * SR)
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / SR * 5 / secs)
    ir[0] = 0
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    y /= np.abs(y).max() + 1e-9
    return x * (1 - mix) + y * mix * np.abs(x).max()


bus_music = np.zeros((N, 2))
bus_sfx = np.zeros((N, 2))


def put(bus, t, sig, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= N:
        return
    sig = sig[:N - i]
    l, r = np.sqrt(0.5 * (1 - pan)), np.sqrt(0.5 * (1 + pan))
    bus[i:i + len(sig), 0] += sig * gain * l
    bus[i:i + len(sig), 1] += sig * gain * r


# ------------------------------------------------------------------ music bed
t = np.arange(N) / SR
pad = np.zeros(N)
for f, a, lfo in ((55.0, 0.30, 0.05), (82.41, 0.20, 0.07), (110.0, 0.16, 0.031), (130.81, 0.10, 0.043),
                  (164.81, 0.06, 0.057), (55.3, 0.18, 0.021)):
    pad += a * np.sin(2 * np.pi * f * t + 3 * np.sin(2 * np.pi * 0.1 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * lfo * t))
air = bp_noise(N, 200, 1400) * 0.05 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.03 * t))
swell = np.ones(N) * 0.75
for a, b, g in ((35.6, 41.2, 0.5), (63.5, 70.4, 0.35), (88.0, 91.0, 0.25), (125.5, 140.0, 0.55)):
    m = (t >= a) & (t <= b)
    swell[m] += g * np.sin(np.pi * (t[m] - a) / (b - a))
fade = np.clip(t / 3.0, 0, 1) * np.clip((144.6 - t) / 3.5, 0, 1)
music = (pad + air) * swell * fade
bus_music[:, 0] += music * 0.9
bus_music[:, 1] += np.roll(music, 300) * 0.9

# heartbeat-like tension pulses
for a, b in ((35.6, 41.0), (63.4, 69.8), (134.0, 138.0)):
    x = a
    while x < b:
        n = int(0.35 * SR)
        thump = np.sin(2 * np.pi * 52 * np.arange(n) / SR) * env(n, 0.005, 0.09)
        put(bus_music, x, thump, 0.55)
        put(bus_music, x + 0.24, thump, 0.35)
        x += 1.0

# sparse minor-key bell motif
def bell(f, d=3.0):
    n = int(d * SR)
    tt = np.arange(n) / SR
    return sum(a * np.sin(2 * np.pi * f * k * tt) * np.exp(-tt * (1.5 + k)) for k, a in ((1, 1), (2.76, 0.35), (5.4, 0.12)))


for when, notes in ((0.6, (220, 261.6)), (21.0, (196, 233.1)), (51.5, (220, 174.6)), (70.2, (246.9, 220)),
                    (89.2, (220, 261.6)), (110.8, (196, 174.6)), (126.0, (220, 207.7))):
    for k, f in enumerate(notes):
        put(bus_music, when + k * 0.55, bell(f), 0.06, pan=-0.3 + 0.6 * k)

# ------------------------------------------------------------------ SFX
def click(f=2400, d=0.03):
    n = int(d * SR)
    return (bp_noise(n, 1500, 9000) * env(n, 0.0005, 0.004) + np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, 0.001, 0.012) * 0.6)


def paper():
    n = int(0.45 * SR)
    s = bp_noise(n, 700, 7000) * env(n, 0.02, 0.12)
    s *= 0.5 + 0.5 * (rng.random(n) > 0.6)
    return np.convolve(s, np.ones(40) / 40, 'same') * 3


def whoosh():
    n = int(1.1 * SR)
    tt = np.arange(n) / n
    return bp_noise(n, 250, 3000) * np.sin(np.pi * tt) ** 2


def stamp():
    n = int(0.9 * SR)
    tt = np.arange(n) / SR
    body = np.sin(2 * np.pi * (70 - 30 * tt) * tt) * env(n, 0.002, 0.16)
    hit = bp_noise(n, 300, 5000) * env(n, 0.0005, 0.02)
    return reverb(body * 0.9 + hit * 0.6, 0.8, 0.2)


def impact():
    n = int(4.0 * SR)
    tt = np.arange(n) / SR
    body = np.sin(2 * np.pi * (48 - 12 * tt / 4) * tt) * env(n, 0.004, 0.7)
    return reverb(body + bp_noise(n, 80, 1200) * env(n, 0.002, 0.25) * 0.4, 2.6, 0.35)


def scratch(d=0.6):
    n = int(d * SR)
    return bp_noise(n, 2000, 6000) * env(n, 0.03, d / 2.5) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * np.arange(n) / SR))


cues = json.load(open(os.path.join(ROOT, 'timing', 'sfx_cues.json')))
for tc, kind in cues:
    if kind == 'clock_start':
        for k in range(16):
            put(bus_sfx, tc + 0.15 + k, click(2300 if k % 2 else 1900), 0.22, pan=0.15)
    elif kind == 'paper':
        put(bus_sfx, tc, paper(), 0.22, pan=float(rng.uniform(-0.4, 0.4)))
    elif kind == 'type':
        x = tc
        for _ in range(int(rng.integers(5, 9))):
            put(bus_sfx, x, click(float(rng.uniform(1500, 2600)), 0.04), 0.16, pan=float(rng.uniform(-0.3, 0.3)))
            x += float(rng.uniform(0.05, 0.11))
    elif kind in ('marker', 'pen'):
        put(bus_sfx, tc, scratch(0.7 if kind == 'marker' else 0.5), 0.07)
    elif kind == 'stamp':
        put(bus_sfx, tc, stamp(), 0.75)
    elif kind == 'flip':
        put(bus_sfx, tc, paper(), 0.3)
    elif kind == 'whoosh':
        put(bus_sfx, tc - 0.3, whoosh(), 0.10, pan=float(rng.uniform(-0.5, 0.5)))
    elif kind == 'tick_run':
        x, dt = tc, 0.09
        while x < tc + 3.4:
            put(bus_sfx, x, click(2600, 0.02), 0.10)
            x += dt; dt = max(0.03, dt * 0.97)
    elif kind == 'vintage':
        n = int(5.2 * SR)
        rattle = np.zeros(n)
        for k in range(0, n, SR // 24):
            rattle[k:k + 200] += rng.normal(0, 1, 200) * np.exp(-np.arange(200) / 40)
        put(bus_sfx, tc, rattle * np.sin(np.pi * np.arange(n) / n), 0.05)
    elif kind == 'impact':
        put(bus_sfx, tc, impact(), 0.8)

# ------------------------------------------------------------------ ducking under narration
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(ROOT, 'audio', 'narration.wav'), '-ac', '1', '-ar', str(SR),
                      '-f', 'f32le', '-'], capture_output=True).stdout
nar = np.frombuffer(raw, np.float32)
e = np.sqrt(np.convolve(nar.astype(np.float64) ** 2, np.ones(SR // 20) / (SR // 20), 'same'))
e = np.convolve(e, np.ones(SR // 5) / (SR // 5), 'same')
e = np.clip(e / (np.percentile(e, 95) + 1e-9), 0, 1)
duck = np.ones(N)
duck[:len(e)] = 1 - 0.55 * e
mix = bus_music * duck[:, None] * 0.16 + bus_sfx * (0.75 + 0.25 * duck[:, None])
mix = mix[:int(DUR * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.6)
out = os.path.join(ROOT, 'build', 'bed.wav')
os.makedirs(os.path.dirname(out), exist_ok=True)
pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
import wave
with wave.open(out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('wrote', out, f'{len(mix) / SR:.2f}s')
