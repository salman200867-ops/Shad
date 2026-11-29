"""
audio_build.py — assemble the reel's soundtrack and emit the cue sheet.

The picture is cut to the voice, never the other way round, so this runs first:
it downloads the generated takes, splits the narration at its own pauses, lays
narration and dialogue on a timeline with deliberate silence between them,
synthesises a quiet score and room tone underneath, and writes timing/cues.json
for film.py to shoot against.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import numpy as np

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "audio", "raw")
OUT = os.path.join(ROOT, "audio")
TIM = os.path.join(ROOT, "timing")


def sh(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def load(path) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "quiet", "-i", path, "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], check=True, stdout=subprocess.PIPE)
    return np.frombuffer(p.stdout, np.float32).copy()


def save(path, x: np.ndarray):
    x = np.clip(x, -1, 1).astype(np.float32)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "quiet", "-f", "f32le", "-ar", str(SR), "-ac", "1",
                          "-i", "-", "-c:a", "pcm_s16le", path], stdin=subprocess.PIPE)
    p.communicate(x.tobytes())


# ----------------------------------------------------------------------------- split


def voiced_runs(x: np.ndarray, *, thresh_db=-38.0, merge=0.18) -> list[tuple[int, int]]:
    """Voiced spans in samples, with short breath-gaps merged away."""
    win = int(SR * 0.02)
    n = len(x) // win
    env = np.sqrt(np.mean(x[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    loud = (20 * np.log10(env + 1e-12)) > thresh_db
    runs, i = [], 0
    while i < n:
        if loud[i]:
            j = i
            while j < n and loud[j]:
                j += 1
            runs.append([i * win, j * win])
            i = j
        else:
            i += 1
    out = []
    for r in runs:
        if out and r[0] - out[-1][1] < merge * SR:
            out[-1][1] = r[1]
        else:
            out.append(r)
    return [(a, b) for a, b in out if b - a > SR * 0.12]


def split_by_text(x: np.ndarray, paras: list[str], *, pad=0.10) -> list[np.ndarray]:
    """Cut a multi-paragraph read into its paragraphs.

    Pause length alone is not a reliable paragraph marker — a dramatic pause
    inside a sentence can be the longest gap in the take. So each boundary is
    predicted from how far through the text it falls, and then snapped to the
    nearest real pause.
    """
    runs = voiced_runs(x, thresh_db=-38.0)
    if len(runs) < len(paras):
        return [x]
    weights = np.array([max(1, len(p.replace(" ", ""))) for p in paras], float)
    frac = np.cumsum(weights / weights.sum())[:-1]
    voiced_len = sum(b - a for a, b in runs)
    cum, want = 0.0, []
    acc = []
    for a, b in runs:                       # time at the end of each run, in voiced samples
        cum += b - a
        acc.append(cum)
    for f in frac:
        target = f * voiced_len
        want.append(int(np.argmin([abs(c - target) for c in acc])))
    cuts, last = [], -1
    for i in want:                          # keep boundaries strictly increasing
        i = max(i, last + 1)
        i = min(i, len(runs) - 2)
        cuts.append(i)
        last = i
    out, start = [], 0
    for c in cuts + [len(runs) - 1]:
        s = max(0, int(runs[start][0] - pad * SR))
        e = min(len(x), int(runs[c][1] + pad * SR))
        out.append(x[s:e])
        start = c + 1
    return out


def split_on_silence(x: np.ndarray, *, groups: int | None = None, thresh_db=-38.0,
                     min_sil=0.30, pad=0.10) -> list[np.ndarray]:
    """Cut at pauses. With `groups`, keep only the (groups-1) longest pauses, so
    paragraph breaks survive and sentence breaks inside a paragraph do not."""
    runs = voiced_runs(x, thresh_db=thresh_db)
    if not runs:
        return [x]
    if groups and len(runs) > groups:
        gaps = sorted(((runs[i + 1][0] - runs[i][1], i) for i in range(len(runs) - 1)), reverse=True)
        cuts = sorted(i for _, i in gaps[:groups - 1])
    else:
        cuts = [i for i in range(len(runs) - 1) if runs[i + 1][0] - runs[i][1] >= min_sil * SR]
    out, start = [], 0
    for c in cuts + [len(runs) - 1]:
        s = max(0, int(runs[start][0] - pad * SR))
        e = min(len(x), int(runs[c][1] + pad * SR))
        out.append(x[s:e])
        start = c + 1
    return out


def resample(x: np.ndarray, factor: float) -> np.ndarray:
    n = int(len(x) / factor)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def norm(x: np.ndarray, peak=0.86) -> np.ndarray:
    m = float(np.max(np.abs(x)) + 1e-9)
    return (x * (peak / m)).astype(np.float32)


# ----------------------------------------------------------------------------- score


def reverb(x: np.ndarray, *, decay=1.5, mix=0.28) -> np.ndarray:
    n = int(SR * decay)
    rng = np.random.default_rng(3)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-np.linspace(0, 7, n)).astype(np.float32)
    ir[:int(SR * 0.012)] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    wet = np.convolve(x, ir)[:len(x)]
    return ((1 - mix) * x + mix * wet).astype(np.float32)


def pluck(freq: float, dur: float, *, amp=0.25, seed=0) -> np.ndarray:
    """Karplus–Strong: a warm, woody note that suits a small acoustic score."""
    n = int(SR * dur)
    N = max(2, int(SR / freq))
    rng = np.random.default_rng(seed)
    buf = rng.standard_normal(N).astype(np.float32)
    buf -= buf.mean()
    out = np.zeros(n, np.float32)
    idx = 0
    for i in range(n):
        out[i] = buf[idx]
        buf[idx] = 0.4985 * (buf[idx] + buf[(idx + 1) % N])
        idx = (idx + 1) % N
    env = np.exp(-np.linspace(0, 4.2, n)).astype(np.float32)
    return out * env * amp


def drone(freq: float, dur: float, *, amp=0.06) -> np.ndarray:
    t = np.arange(int(SR * dur), dtype=np.float32) / SR
    y = np.zeros_like(t)
    for k, g in ((1, 1.0), (2, 0.35), (3, 0.16), (5, 0.07)):
        y += g * np.sin(2 * np.pi * freq * k * t + k * 0.6)
    y *= 1.0 + 0.04 * np.sin(2 * np.pi * 0.18 * t)          # slow breath
    fade = np.minimum(1.0, np.minimum(t / 2.5, (dur - t) / 3.0))
    return (y * amp * np.clip(fade, 0, 1)).astype(np.float32)


def room_tone(dur: float, *, amp=0.012, seed=5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * dur)
    x = rng.standard_normal(n).astype(np.float32)
    # brown-ish noise: the low rumble of a city evening
    b = np.cumsum(x) / 300.0
    b -= np.convolve(b, np.ones(2001) / 2001, mode="same")
    return (b * amp).astype(np.float32)


def fan_hum(dur: float, *, amp=0.016) -> np.ndarray:
    t = np.arange(int(SR * dur), dtype=np.float32) / SR
    wob = 0.5 + 0.5 * np.sin(2 * np.pi * 4.1 * t)
    return ((0.6 * np.sin(2 * np.pi * 96 * t) + 0.4 * np.sin(2 * np.pi * 143 * t)) *
            (0.75 + 0.25 * wob) * amp).astype(np.float32)


def thud(dur=0.45, *, amp=0.5, f0=110.0) -> np.ndarray:
    t = np.arange(int(SR * dur), dtype=np.float32) / SR
    f = f0 * np.exp(-t * 9)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
    rng = np.random.default_rng(7)
    y += rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 55) * 0.35
    return (y * amp).astype(np.float32)


# ----------------------------------------------------------------------------- build


def main():
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(TIM, exist_ok=True)
    urls = json.load(open(os.path.join(RAW, "urls.json")))
    for key, url in urls.items():
        dst = os.path.join(RAW, key + ".mp3")
        if not os.path.exists(dst):
            sh("curl", "-sSL", "-o", dst, url)

    NARR_SPOKEN = [
        "मुंबई की एक इमारत। इकसठ घर। हर घर ने पूरे पैसे दिए — उन्नीस सौ अट्ठानवे में।",
        "मगर ज़मीन का कागज़, conveyance, कभी नहीं हुआ।",
        "और बीस साल तक, हर सोसाइटी मीटिंग में यही एक जुमला चलता रहा।",
        "देरी सिर्फ़ बिल्डर ने नहीं की। देरी में सबका हिस्सा था।",
        "और दरवाज़े के उस तरफ़, जवाब हमेशा एक ही रहा।",
        "फिर दो हज़ार उन्नीस में, इसी ज़मीन को नया एफ़ एस आई मिला। और उसी दिन, बीस साल की ख़ामोशी टूटी।",
        "इसका जवाब क़ानून डेढ़ सौ साल पहले दे चुका है। गाय अमानत में रखी जाए, और बछड़ा जन्मे — तो बछड़ा भी मालिक का है।",
    ]
    narr = split_by_text(load(os.path.join(RAW, "narration.mp3")), NARR_SPOKEN)
    print(f"narration split into {len(narr)} chunks: " +
          ", ".join(f"{len(c)/SR:.1f}s" for c in narr))
    seth = split_on_silence(load(os.path.join(RAW, "seth.mp3")), groups=2)
    print(f"seth split into {len(seth)}: " + ", ".join(f"{len(c)/SR:.1f}s" for c in seth))

    joshi = load(os.path.join(RAW, "joshi.mp3"))
    chair = load(os.path.join(RAW, "chairman.mp3"))
    suman = load(os.path.join(RAW, "suman.mp3"))
    young = load(os.path.join(RAW, "young.mp3"))
    kal = seth[0]
    zameen = seth[-1] if len(seth) > 1 else seth[0]

    NTEXT = [
        "मुंबई की एक इमारत। इकसठ घर। हर घर ने पूरे पैसे दिए — 1998 में।",
        "मगर ज़मीन का कागज़ — conveyance — कभी नहीं हुआ।",
        "और बीस साल तक, हर सोसाइटी मीटिंग में यही एक जुमला चलता रहा।",
        "देरी सिर्फ़ बिल्डर ने नहीं की। देरी में सबका हिस्सा था।",
        "और दरवाज़े के उस तरफ़, जवाब हमेशा एक ही रहा।",
        "फिर 2019 में, इसी ज़मीन को नया FSI मिला। और उसी दिन, बीस साल की ख़ामोशी टूटी।",
        "क़ानून इसका जवाब डेढ़ सौ साल पहले दे चुका है। गाय अमानत में रखी जाए, और बछड़ा जन्मे — तो बछड़ा भी मालिक का है।",
    ]
    while len(narr) < len(NTEXT):            # if a pause was too short to detect
        NTEXT = NTEXT[:len(narr)]

    cues: list[dict] = []
    tracks: list[tuple[float, np.ndarray, float]] = []     # (start, audio, gain)
    t = 1.2

    def envelope(a: np.ndarray, hz: int = 50) -> list[float]:
        """Loudness at 50 Hz, 0..1 — what drives the jaw in film.py."""
        win = max(1, SR // hz)
        n = len(a) // win
        if n == 0:
            return [0.0]
        e = np.sqrt(np.mean(a[:n * win].reshape(n, win) ** 2, axis=1) + 1e-9)
        e = e / (float(np.percentile(e, 95)) + 1e-9)
        return [round(float(v), 2) for v in np.clip(e, 0, 1.4)]

    def place(audio, gain, speaker, text, after=0.5, shot=None):
        nonlocal t
        start = t
        tracks.append((start, audio, gain))
        c = dict(t0=round(start, 3), t1=round(start + len(audio) / SR, 3),
                 who=speaker, text=text, shot=shot)
        if speaker != "narr":
            c["env"] = envelope(audio)
        cues.append(c)
        t = start + len(audio) / SR + after
        return start

    place(narr[0], 1.0, "narr", NTEXT[0], after=0.45, shot="chawl")
    place(narr[1], 1.0, "narr", NTEXT[1], after=0.80, shot="chawl")
    place(narr[2], 1.0, "narr", NTEXT[2], after=0.55, shot="meeting")
    place(joshi, 1.0, "joshi", "अगली मीटिंग में रखेंगे।", after=0.40, shot="meeting")
    place(chair, 0.98, "chairman", "बिल्डर अच्छा आदमी है… रिश्ता क्यों ख़राब करें?", after=0.35, shot="meeting")
    place(suman, 0.98, "suman", "मेरा फ़्लैट बिकने वाला है, मुझे झगड़ा नहीं चाहिए।", after=0.35, shot="meeting")
    place(young, 0.98, "young", "मुझे क्या, मैं तो नया आया हूँ।", after=0.75, shot="meeting")
    place(narr[3], 1.0, "narr", NTEXT[3], after=0.85, shot="meeting")
    place(narr[4], 1.0, "narr", NTEXT[4], after=0.45, shot="door")
    for i, (f, g_) in enumerate(((1.000, 1.0), (0.965, 0.92), (1.045, 0.86))):
        place(resample(kal, f), g_, "seth", "कल आ जाओ।", after=0.55 + i * 0.25, shot="door")
    place(narr[5], 1.0, "narr", NTEXT[5], after=0.40, shot="site")
    place(zameen, 1.0, "seth", "ज़मीन तो मेरे नाम पर है।", after=0.85, shot="site")
    # The closing paragraph is two sentences and wrapped to two caption lines,
    # which breaks the one-line limit. Split it at its own pause so each cue is
    # a whole thought that starts on its own first spoken word.
    tail = narr[6] if len(narr) > 6 else None
    if tail is not None:
        halves = split_on_silence(tail, groups=2)
        texts = ["क़ानून इसका जवाब डेढ़ सौ साल पहले दे चुका है।",
                 "गाय अमानत में रखी जाए, और बछड़ा जन्मे — तो बछड़ा भी मालिक का है।"]
        if len(halves) == 2:
            for h, txt in zip(halves, texts):
                place(h, 1.0, "narr", txt, after=0.12, shot="pasture")
        else:
            place(tail, 1.0, "narr", texts[0] + " " + texts[1], after=0.35, shot="pasture")
    for i in range(7, len(narr)):
        place(narr[i], 1.0, "narr", NTEXT[-1], after=0.35, shot="pasture")

    total = t + 4.2
    n = int(SR * total)
    voice = np.zeros(n, np.float32)
    for start, a, gain in tracks:
        s = int(start * SR)
        e = min(n, s + len(a))
        voice[s:e] += norm(a, 0.80)[:e - s] * gain

    # --- score: a slow modal figure that never competes with the voice
    bed = np.zeros(n, np.float32)
    bed[:] += drone(73.42, total, amp=0.052)                  # D2
    bed[:] += drone(110.0, total, amp=0.026)                  # A2
    scale = [293.66, 329.63, 349.23, 440.0, 493.88, 587.33]   # D dorian-ish
    rng = np.random.default_rng(12)
    pos = 2.0
    k = 0
    while pos < total - 3.0:
        f = scale[[0, 2, 1, 3, 2, 4, 3, 5][k % 8]]
        note = reverb(pluck(f, 3.0, amp=0.17, seed=k), decay=1.8, mix=0.34)
        s = int(pos * SR)
        e = min(n, s + len(note))
        bed[s:e] += note[:e - s]
        pos += float(rng.choice([1.6, 2.1, 2.6]))
        k += 1
    bed += room_tone(total, amp=0.013)

    # room tone changes with the room: the fan only hums in the meeting
    meet = [c for c in cues if c["shot"] == "meeting"]
    if meet:
        ms, me = int(meet[0]["t0"] * SR) - SR, int(meet[-1]["t1"] * SR) + SR
        seg = fan_hum((me - ms) / SR, amp=0.020)
        bed[max(0, ms):max(0, ms) + len(seg)] += seg[:max(0, n - max(0, ms))]

    # the register closing, on the secretary's line
    for c in cues:
        if c["who"] == "joshi":
            s = int((c["t1"] + 0.10) * SR)
            tdd = thud(0.5, amp=0.40)
            bed[s:s + len(tdd)] += tdd[:max(0, n - s)]

    # duck the bed under every voice cue
    duck = np.ones(n, np.float32)
    for c in cues:
        s, e = int((c["t0"] - 0.25) * SR), int((c["t1"] + 0.35) * SR)
        duck[max(0, s):min(n, e)] = 0.34
    k = int(SR * 0.25)
    duck = np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32)

    mix = voice * 0.92 + bed * duck
    fade = int(SR * 1.6)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix[:int(SR * 0.6)] *= np.linspace(0, 1, int(SR * 0.6))
    mix = np.tanh(mix * 1.25) * 0.82

    save(os.path.join(OUT, "mix.wav"), mix)
    json.dump(dict(duration=round(total, 3), sr=SR, cues=cues),
              open(os.path.join(TIM, "cues.json"), "w"), ensure_ascii=False, indent=1)
    print(f"total {total:.2f}s, {len(cues)} cues -> audio/mix.wav, timing/cues.json")
    for c in cues:
        print(f"  {c['t0']:6.2f} {c['t1']:6.2f}  {c['who']:9s} {c['shot'] or '-':8s} {c['text'][:46]}")


if __name__ == "__main__":
    main()
