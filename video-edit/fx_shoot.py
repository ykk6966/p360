"""Effects overlay for the "shoot" trend clip: BANG! + 💥 on each shot, flash on each fall,
HA HA + 😂 while she lies there, sparkles at the edges, hearts at the end.
Raw RGBA frames on stdout; times are seconds of the trimmed clip.
"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 12.3
SHOTS = [4.10, 9.50]          # finger-gun "shoot"
FALLS = [4.70, 9.90]          # she hits the bed
HEARTS_AT = DUR - 1.6

LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
fbang = ImageFont.truetype(LATIN, 150)
fha = ImageFont.truetype(LATIN, 96)
femo = ImageFont.truetype(EMOJI, 109)


def emoji(ch, size):
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=femo, embedded_color=True)
    return im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)


def text_img(txt, font, fill, stroke=8, stroke_fill=(0, 0, 0, 255)):
    l, t, r, b = font.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 4, b - t + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-l + 2, -t + 2), txt, font=font, fill=fill,
                            stroke_width=stroke, stroke_fill=stroke_fill)
    return im


def pop(x):
    x = max(0.0, min(1.0, x))
    return 1 + 0.3 * math.sin(math.pi * x) * (1 - x) if x < 1 else 1.0


def fade(t, s, e, d=0.15):
    return max(0.0, min(1.0, (t - s) / d, (e - t) / d))


def paste(frame, im, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if alpha < 1.0:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


BOOM = emoji("\U0001F4A5", 260)
LAUGH = emoji("\U0001F602", 210)
HEART = emoji("\u2764\ufe0f", 90)
SPARK = emoji("\u2728", 66)
BANG = text_img("BANG!", fbang, (255, 214, 0, 255), stroke=10, stroke_fill=(200, 0, 40, 255)).rotate(
    -8, expand=True, resample=Image.BICUBIC)
HA = [text_img("HA", fha, c, stroke=6) for c in
      [(255, 64, 129, 255), (124, 77, 255, 255), (255, 193, 7, 255), (0, 200, 255, 255)]]

random.seed(11)
ZONES = [(780, 1040, 40, 220)]   # top corners only, away from faces
sparkles = []
for _ in range(14):
    x0, x1, y0, y1 = random.choice(ZONES)
    sparkles.append((random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(0, DUR),
                     random.uniform(0.6, 1.0)))
hearts = [(random.uniform(150, W - 150), random.uniform(0, 0.7), random.uniform(0.7, 1.2)) for _ in range(9)]

out = sys.stdout.buffer
for i in range(int(round(DUR * FPS))):
    t = i / FPS
    f = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    for x, y, ph, sc in sparkles:
        a = max(0.0, math.sin((t + ph) * 2.2)) ** 3
        if a > 0.05:
            paste(f, SPARK, x, y + 6 * math.sin(t + ph), sc * (0.7 + 0.3 * a), a * 0.85)

    # BANG! + 💥 on each shot, top-left beside the raised hand, clear of faces
    for s in SHOTS:
        if s <= t < s + 0.9:
            k, a = t - s, fade(t, s, s + 0.9, 0.12)
            paste(f, BOOM, 230, 330, pop(k / 0.25) * (1 + 0.15 * k), a)
            paste(f, BANG, 360, 150, pop(k / 0.25), a)

    # HA HA + 😂 after each fall
    for s in FALLS:
        e = s + 1.7
        if s + 0.3 <= t < e:
            k, a = t - s - 0.3, fade(t, s + 0.3, e, 0.2)
            for j, im in enumerate(HA):
                if k > j * 0.12:
                    paste(f, im.rotate(-12 + 8 * j, expand=True, resample=Image.BICUBIC),
                          W - 200 + 25 * (j % 2), 560 + j * 95, pop((k - j * 0.12) / 0.3), a)
            bounce = abs(math.sin(k * 6)) * 40 * max(0.0, 1 - k / 1.5)
            paste(f, LAUGH.rotate(10 * math.sin(k * 5), resample=Image.BICUBIC),
                  W - 230, 1080 - bounce, pop(k / 0.35), a)

    # white flash as she hits the bed
    for s in FALLS:
        if s <= t < s + 0.18:
            f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(150 * (1 - (t - s) / 0.18)))))

    if t >= HEARTS_AT:
        for x, delay, sc in hearts:
            k = t - HEARTS_AT - delay
            if k > 0:
                paste(f, HEART, x + 30 * math.sin(k * 3), H - 250 - k * 420, sc, max(0.0, 1 - k / 1.6))

    out.write(f.tobytes())
