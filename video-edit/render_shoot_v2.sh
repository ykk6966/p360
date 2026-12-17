#!/bin/bash
# Shoot trend edit v2. Usage: bash render_shoot_v2.sh <out.mp4>
set -euo pipefail
cd "$(dirname "$0")"
IN=raw-footage/clip2_raw.mov; SS=1.5; DUR=12.33; OUT=${1:-export/shoot_trend_v2.mp4}
IFS=x read SW SH < <(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x $IN)
J=$(ffmpeg -hide_banner -nostats -ss $SS -t $DUR -i $IN -vn -af "highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
AF=$(echo "$J" | python3 -c "import json,sys;j=json.load(sys.stdin);print(f\"highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000\")")
# denoise first (noise turns into blur when upscaled), then brighten faces without changing hue
PRE="fps=30,hqdn3d=2:1.5:3:3,curves=all='0/0 0.25/0.33 0.55/0.66 1/1',eq=brightness=0.02:contrast=1.05:saturation=1.07"
ffmpeg -hide_banner -loglevel error -ss $SS -t $DUR -i $IN -vf "$PRE" -f rawvideo -pix_fmt rgb24 - \
 | python3 -I edit_shoot_v2.py $SW $SH $DUR \
 | ffmpeg -hide_banner -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - -ss $SS -t $DUR -i $IN \
   -map 0:v -map 1:a -vf "fade=t=in:st=0:d=0.2,format=yuv420p" -af "$AF" \
   -c:v libx264 -preset slow -crf 18 -profile:v high -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
