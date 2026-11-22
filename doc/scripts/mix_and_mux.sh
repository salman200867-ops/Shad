#!/usr/bin/env bash
# Mix narration (dominant) + synthesized bed, loudness-normalise, mux with picture.
# usage: scripts/mix_and_mux.sh build/video_480p.mp4 out/CS51_480p.mp4
set -euo pipefail
cd "$(dirname "$0")/.."
VID=${1:-build/video_480p.mp4}
OUT=${2:-out/CS51_The_Land_Lease_That_Expired_in_1973_480p.mp4}
mkdir -p "$(dirname "$OUT")"
ffmpeg -v error -y -i audio/narration.wav -i build/bed.wav -filter_complex \
 "[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,volume=1.0[n];\
  [1:a]volume=1.0[b];[n][b]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=9[a]" \
 -map "[a]" -ar 48000 build/mix.wav
ffmpeg -v error -y -i "$VID" -i build/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 160k -shortest -movflags +faststart "$OUT"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact "$OUT"
