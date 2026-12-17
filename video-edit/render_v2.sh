#!/bin/bash
# Render the dosa trend Reel with effects. Usage: bash render_v2.sh <out.mp4>
set -euo pipefail
cd "$(dirname "$0")"
IN=raw-footage/dosa_raw.mov; SS=1.1; OUT=${1:-export/dosa_trend_v2.mp4}
J=$(ffmpeg -hide_banner -nostats -ss $SS -i $IN -vn -af "highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
AF=$(echo "$J" | python3 -c "import json,sys;j=json.load(sys.stdin);print(f\"highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000\")")
# punch zoom on the "Naanu!" punchline
Z="if(between(it,8.8,10.4),1+0.12*min(1,(it-8.8)/0.25)*min(1,(10.4-it)/0.4),1)"
# brighten: lift shadows and midtones (faces) without changing hue, plus a light soft glow
GRADE="curves=all='0/0 0.25/0.33 0.55/0.66 1/1',eq=brightness=0.02:contrast=1.03:saturation=1.05"
python3 -I fx_overlay.py | ffmpeg -hide_banner -loglevel error -y -ss $SS -t 13 -i $IN -f rawvideo -pix_fmt rgba -s 1080x1920 -r 30 -i - \
 -filter_complex "[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,$GRADE,unsharp=5:5:0.5,split[b][g];[g]gblur=sigma=16[gl];[b][gl]blend=all_mode=screen:all_opacity=0.10,zoompan=z='$Z':x='iw/2-iw/zoom/2':y='ih/2.6-ih/zoom/2.6':d=1:s=1080x1920:fps=30,fade=t=in:st=0:d=0.15[v];[v][1:v]overlay=format=auto,format=yuv420p[out]" \
 -map "[out]" -map 0:a -af "$AF" -c:v libx264 -preset slow -crf 20 -profile:v high -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
