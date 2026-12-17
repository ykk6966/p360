# Video editing rules

This `video-edit/` folder is a video editing studio inside the p360 repo. Keep all video work inside this folder; never touch the rest of p360.

## Folders
- `video-edit/raw-footage/` original clips. Never modify or delete these; always write new files.
- `video-edit/reference/` creator videos to copy the style of, plus music, logos, fonts.
- `video-edit/export/` finished videos only. Name them `<topic>_<YYYYMMDD>_v<N>.mp4`.

## Tools (install if missing — the cloud container is reset between sessions)
- ffmpeg / ffprobe: cutting, joining, resizing, speed, audio, burning subtitles.
- Whisper (`pip install openai-whisper`): auto-captions. Use the `small` model; Hindi/Hinglish audio → `--language hi` or let it auto-detect.
- yt-dlp (`pip install yt-dlp`): download reference videos, only when the network allows the site.
- HyperFrames (`npm install -g hyperframes`): animated titles, text overlays, intros/outros rendered from HTML.

## Default style (Instagram Reels / Shorts)
- 1080x1920, 9:16, 30 fps, H.264 + AAC, `-movflags +faststart`, target under 50 MB.
- Cut dead air and silences longer than ~0.5 s; keep the pace fast.
- Hook in the first 2 seconds.
- Captions: bold, large, centered in the lower third, 2–4 words per line, key word highlighted.
- Normalize audio loudness to about -14 LUFS; background music ducked under speech.

## Reference videos
Before editing, run ffprobe on files in `video-edit/reference/` and match their resolution,
pacing (average shot length), caption style and music volume. Describe the style you
inferred to the user before applying it.

## Workflow
1. ffprobe every input and report duration, resolution and fps.
2. Confirm the plan in one short message if the request is ambiguous.
3. Render to `video-edit/export/`, then ffprobe the result and report size and length.
4. Send the export to the user as a file.
