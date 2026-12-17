"""Render a transparent effects overlay (captions, stickers, sparkles) as raw RGBA frames on stdout.

Usage: python3 fx_overlay.py | ffmpeg -f rawvideo -pix_fmt rgba -s 1080x1920 -r 30 -i - ...
Timings are in seconds of the trimmed clip.
"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 13.0
TAMIL = "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"
LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"

# (start, end, tamil line, english subtitle)
LINES = [
    (0.20, 1.50, "அம்மா அம்மா", "Mom, Mom"),
    (2.20, 4.30, "சட்னி வச்சது யாரு?", "Who made the chutney?"),
    (4.30, 6.20, "அம்மா அம்மா", "Mom, Mom"),
    (6.20, 8.70, "அதை வாங்கி தின்னது யாரு?", "Who grabbed it and ate it?"),
    (8.80, 10.6, "நானு! நானு!", "Me! Me!"),
]
DATE = (0.0, 2.2, "17-Dec-2026")
HAHA = (8.8, 10.8)
HEARTS = (11.0, 13.0)
SHOW_TAMIL = False  # big Tamil words at the top; English subtitle stays
SHOW_DATE = False   # date stamp at the start

ftam = ImageFont.truetype(TAMIL, 92)
feng = ImageFont.truetype(LATIN, 46)
fdate = ImageFont.truetype(LATIN, 58)
fha = ImageFont.truetype(LATIN, 96)
femo = ImageFont.truetype(EMOJI, 109)


def emoji(ch, size):
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=femo, embedded_color=True)
    return im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)


LAUGH = emoji("\U0001F602", 220)
HEART = emoji("\u2764\ufe0f", 90)
SPARK = emoji("\u2728", 70)


def ease_pop(x):
    """0..1 -> scale with a small overshoot (pop-in)."""
    x = max(0.0, min(1.0, x))
    return 1 + 0.25 * math.sin(math.pi * x) * (1 - x) if x < 1 else 1.0


def text_img(txt, font, fill, stroke=8):
    l, t, r, b = font.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 4, b - t + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-l + 2, -t + 2), txt, font=font, fill=fill,
                            stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return im


def fit(im, maxw=W - 80):
    return im if im.width <= maxw else im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)


def paste_center(frame, im, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if alpha < 1.0:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    frame.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def fade(t, s, e, d=0.15):
    return max(0.0, min(1.0, (t - s) / d, (e - t) / d))


random.seed(7)
# sparkles only at the frame edges, never over faces
SPARK_ZONES = [(900, 1050, 380, 1000), (30, 150, 1050, 1500), (880, 1050, 1150, 1450)]
sparkles = []
for _ in range(18):
    x0, x1, y0, y1 = random.choice(SPARK_ZONES)
    sparkles.append((random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(0, DUR),
                     random.uniform(0.6, 1.0)))
hearts = [(random.uniform(150, W - 150), random.uniform(0, 0.8), random.uniform(0.7, 1.2)) for _ in range(9)]
cache_tam = {l[2]: fit(text_img(l[2], ftam, (255, 255, 255, 255))) for l in LINES}
cache_eng = {l[3]: text_img(l[3], feng, (255, 255, 255, 255), stroke=5) for l in LINES}
date_im = text_img(DATE[2], fdate, (255, 255, 255, 255), stroke=5)
ha_cols = [(255, 64, 129, 255), (124, 77, 255, 255), (255, 193, 7, 255), (0, 200, 255, 255)]
ha_ims = [text_img("HA", fha, c, stroke=6) for c in ha_cols]

out = sys.stdout.buffer
for i in range(int(DUR * FPS)):
    t = i / FPS
    f = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # twinkling sparkles, gentle, all the way through
    for x, y, ph, sc in sparkles:
        a = max(0.0, math.sin((t + ph) * 2.2)) ** 3
        if a > 0.05:
            paste_center(f, SPARK, x, y + 6 * math.sin(t + ph), sc * (0.7 + 0.3 * a), a * 0.85)

    # date stamp at the start, like the reference
    if SHOW_DATE and DATE[0] <= t < DATE[1]:
        paste_center(f, date_im, W / 2, H - 430, 1.0, fade(t, *DATE[:2], d=0.25))

    # Tamil word caption at the top + small English subtitle at the bottom
    for s, e, tam, eng in LINES:
        if s <= t < e:
            a = fade(t, s, e, 0.1)
            if SHOW_TAMIL:
                paste_center(f, cache_tam[tam], W / 2, 260, ease_pop((t - s) / 0.3), a)
            paste_center(f, cache_eng[eng], W / 2, H - 330, 1.0, a)

    # "Naanu!" punchline: HA HA stack + laughing emoji bouncing in
    if HAHA[0] <= t < HAHA[1]:
        k = t - HAHA[0]
        a = fade(t, *HAHA, d=0.2)
        for j, im in enumerate(ha_ims):
            if k > j * 0.12:
                paste_center(f, im.rotate(-12 + 8 * j, expand=True, resample=Image.BICUBIC),
                             W - 210 + 25 * (j % 2), 640 + j * 95, ease_pop((k - j * 0.12) / 0.3), a)
        bounce = abs(math.sin(k * 6)) * 40 * max(0.0, 1 - k / 1.5)
        paste_center(f, LAUGH.rotate(10 * math.sin(k * 5), resample=Image.BICUBIC),
                     230, 1180 - bounce, ease_pop(k / 0.35), a)

    # floating hearts at the wave goodbye
    if HEARTS[0] <= t < HEARTS[1]:
        for x, delay, sc in hearts:
            k = t - HEARTS[0] - delay
            if k > 0:
                paste_center(f, HEART, x + 30 * math.sin(k * 3), H - 250 - k * 420, sc,
                             max(0.0, 1 - k / 1.6))

    # quick white flash on the punchline
    if HAHA[0] <= t < HAHA[0] + 0.2:
        a = int(150 * (1 - (t - HAHA[0]) / 0.2))
        f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a)))

    out.write(f.tobytes())
