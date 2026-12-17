#!/bin/bash
# Render the "shoot" trend Reel. Usage: bash render_shoot.sh <out.mp4>
set -euo pipefail
cd "$(dirname "$0")"
IN=raw-footage/clip2_raw.mov; SS=1.5; DUR=12.33; OUT=${1:-export/shoot_trend_v1.mp4}
J=$(ffmpeg -hide_banner -nostats -ss $SS -t $DUR -i $IN -vn -af "highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
AF=$(echo "$J" | python3 -c "import json,sys;j=json.load(sys.stdin);print(f\"highpass=f=80,loudnorm=I=-13:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000\")")
# punch zoom on each shot, small shake as she lands
Z="1+0.10*(between(it,4.1,4.7)+between(it,9.5,10.1))+0.05*(between(it,4.7,5.0)+between(it,9.9,10.2))"
SX="18*sin(it*90)*(between(it,4.7,5.0)+between(it,9.9,10.2))"
GRADE="curves=all='0/0 0.25/0.33 0.55/0.66 1/1',eq=brightness=0.02:contrast=1.03:saturation=1.05"
python3 -I fx_shoot.py $DUR | ffmpeg -hide_banner -loglevel error -y -ss $SS -t $DUR -i $IN -f rawvideo -pix_fmt rgba -s 1080x1920 -r 30 -i - \
 -filter_complex "[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,$GRADE,unsharp=5:5:0.5,split[b][g];[g]gblur=sigma=16[gl];[b][gl]blend=all_mode=screen:all_opacity=0.10,zoompan=z='$Z':x='iw/2-iw/zoom/2+($SX)':y='ih/2.6-ih/zoom/2.6':d=1:s=1080x1920:fps=30,fade=t=in:st=0:d=0.15[v];[v][1:v]overlay=format=auto,format=yuv420p[out]" \
 -map "[out]" -map 0:a -af "$AF" -c:v libx264 -preset slow -crf 20 -profile:v high -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
