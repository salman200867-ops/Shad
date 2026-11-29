#!/usr/bin/env bash
# Mux the rendered picture with the built soundtrack and normalise for the web.
# usage: scripts/mix_and_mux.sh build/video.mp4 out/Kal_Aa_Jao_trial_480p.mp4
set -euo pipefail
IN="${1:-build/video.mp4}"
OUT="${2:-out/Kal_Aa_Jao_trial_480p.mp4}"
AUD="${3:-audio/mix.wav}"
mkdir -p "$(dirname "$OUT")"
ffmpeg -y -v error -i "$IN" -i "$AUD" \
  -filter:a "loudnorm=I=-15:TP=-1.5:LRA=11" \
  -c:v copy -c:a aac -b:a 160k -ar 48000 -shortest "$OUT"
echo "-> $OUT"
ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
