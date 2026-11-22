# THE LAND LEASE THAT EXPIRED IN 1973 — C.S. No. 51, Byculla

An investigative evidence-board documentary rendered with Python, OpenCV, Pillow and FFmpeg. It is synced to the supplied Hindustani narration (`audio/narration.wav`, 2:25).

| Deliverable | File |
|---|---|
| Final 480p documentary (854×480, 24 fps, H.264/AAC) | `out/CS51_The_Land_Lease_That_Expired_in_1973_480p.mp4` |
| Silent visual test (13–27 s: map → 1874 → property card + highlight) | `out/preview_480p_silent.mp4` |
| Research brief (verified facts, discrepancies, open questions, legal context) | `RESEARCH_BRIEF.md` |
| Google Drive evidence index | `EVIDENCE_INDEX.md` (+ machine-readable `assets/manifest.json`) |
| Final Hindustani voiceover script | `VOICEOVER_SCRIPT.md` |
| Cinematic storyboard | `STORYBOARD.md` |

## Pipeline
```
assets/raw/ (Drive originals, git-ignored) ──make_assets.py──► assets/crops/*.png + manifest.json
audio/narration.wav ──align_timing.py──► timing/chunks.json (pause-cut Whisper alignment)
project.py (layout + narration-synced timeline) ─► render.py ─► build/video_<H>p.mp4 + timing/sfx_cues.json
sound_bed.py (original synth score + SFX, ducked under narration) ─► build/bed.wav
mix_and_mux.sh ─► out/…mp4 (loudnorm −15 LUFS, TP −1.5 dB)
```

| Script | Role |
|---|---|
| `scripts/board_engine.py` | Resolution-independent evidence-board engine: world-space cork board, eased camera keyframes with handheld drift and shake, mip-mapped sprites warped only inside their screen bounding box, drop/stamp animations, marker / circle / underline / bar highlights, sagging red strings with pins, grain, vignette, grade LUT. Mixed Hindi/English text is rendered in script runs (Noto Devanagari + DejaVu) |
| `scripts/vintage_engine.py` | Illustrative island map, the 1874 sepia reconstruction (labelled), the tear-off calendar |
| `scripts/project.py` | This film: board layout, camera, highlights, strings, captions, SFX cues |
| `scripts/make_assets.py` | Crops the real documents; contrast and sharpening only; OCR-based PAN blurring |
| `scripts/align_timing.py`, `transcribe.py` | Narration timing (faster-whisper, CTranslate2 "small") |
| `scripts/stills.py` | Quick QA contact sheets at chosen timestamps |

## Commands
```bash
pip install pymupdf opencv-python-headless pillow numpy faster-whisper
apt-get install -y tesseract-ocr tesseract-ocr-mar fonts-noto-core   # OCR + Devanagari fonts
python3 -W ignore scripts/make_assets.py           # needs assets/raw/ (download from Drive; see EVIDENCE_INDEX.md)
python3 -W ignore scripts/render.py --res 480      # ~3.5 min on 4 cores
python3 scripts/sound_bed.py
scripts/mix_and_mux.sh build/video_480p.mp4 out/CS51_The_Land_Lease_That_Expired_in_1973_480p.mp4
# 720p (same project, timeline and audio) — only when wanted:
python3 -W ignore scripts/render.py --res 720 && scripts/mix_and_mux.sh build/video_720p.mp4 out/CS51_…_720p.mp4
# a section only:
python3 -W ignore scripts/render.py --res 480 --t0 13 --t1 27 --out out/preview.mp4
```
FFmpeg settings: `libx264 -preset veryfast -crf 27 -pix_fmt yuv420p`, AAC 160 kb/s, 48 kHz. Every segment is rendered directly at the target size; nothing is downscaled from 1080p.

## Notes
- The AI Geek skill ZIP referenced in the brief was **not** among the uploaded files; only the narration WAV was. The engine was therefore written fresh, following the described architecture (board engine, vintage engine, timing alignment, sound bed, mix/mux).
- The **map and the 1874 sequence are illustrative** and labelled as such on screen. No real seal, photograph or document is imitated. Every document on screen is a crop of the actual record.
- Network limits in this environment blocked Wikimedia, Mahabhulekh, IGR and MCGM. External historical imagery and online record checks remain to-dos (see `RESEARCH_BRIEF.md`).
