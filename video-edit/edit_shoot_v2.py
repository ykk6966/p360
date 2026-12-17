"""Shoot trend, edit v2: sharper upscale, zooms that follow whoever is acting, new effects.

Reads raw RGB frames (source size) on stdin, writes 1080x1920 RGB frames on stdout.
Usage: ffmpeg ... -f rawvideo -pix_fmt rgb24 - | python3 edit_shoot_v2.py SRC_W SRC_H DUR | ffmpeg ...
All times are seconds of the trimmed clip. Positions are fractions of the source frame.
"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SW, SH, DUR = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
W, H, FPS = 1080, 1920, 30

# Camera keyframes: (time, zoom, centre x, centre y). Smoothly eased between keys.
CAM = [
    (0.0, 1.00, 0.50, 0.45),
    (3.6, 1.15, 0.45, 0.42),   # slow push-in while mom acts
    (4.1, 1.22, 0.68, 0.42),   # SHOOT 1: swing to her
    (4.7, 1.15, 0.60, 0.62),   # she drops onto the bed
    (6.2, 1.15, 0.58, 0.60),
    (6.7, 1.22, 0.45, 0.40),   # mom laughing
    (7.8, 1.18, 0.48, 0.42),
    (8.4, 1.05, 0.55, 0.45),   # she jumps back up, go wide
    (9.4, 1.18, 0.62, 0.45),   # SHOOT 2
    (9.9, 1.12, 0.50, 0.66),   # second fall
    (10.3, 1.12, 0.55, 0.66),
    (10.7, 1.45, 0.80, 0.66),  # move onto her lying on the bed
    (11.05, 1.75, 0.86, 0.64), # freeze on her smile
    (DUR, 1.9, 0.87, 0.64),    # slow push-in to the end
]
SHOTS = [4.10, 9.50]
FALLS = [(4.70, 0.55, 0.70), (9.90, 0.45, 0.72)]   # time, landing x, landing y (source fractions)
BOOM_POS = {4.10: (230, 330), 9.50: (190, 1010)}   # 💥 centre per shot; BANG! sits above it
SHAKE = [(4.70, 5.0), (9.90, 10.2)]
FREEZE_T = 11.05   # hold this frame (her laughing face) until the end
BABY_FACE = (0.897, 0.66)   # her face in the frozen frame (source fractions)
HOOK_END = 10.8   # hook text fades out before the freeze so it never covers her
HOOK = "My mini me nailed the SHOOT trend \U0001F929"

FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"


def smooth(x):
    return x * x * (3 - 2 * x)


def cam(t):
    for (t0, z0, x0, y0), (t1, z1, x1, y1) in zip(CAM, CAM[1:]):
        if t0 <= t <= t1:
            k = smooth((t - t0) / (t1 - t0)) if t1 > t0 else 1.0
            return z0 + (z1 - z0) * k, x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
    return CAM[-1][1:]


def crop_box(z, cx, cy, t):
    cw, ch = SW / z, SH / z
    for s, e in SHAKE:
        if s <= t < e:
            amp = (1 - (t - s) / (e - s)) * 0.012 * SW
            cx += amp * math.sin(t * 95) / SW
            cy += amp * math.cos(t * 70) / SH
    x0 = min(max(cx * SW - cw / 2, 0), SW - cw)
    y0 = min(max(cy * SH - ch / 2, 0), SH - ch)
    return x0, y0, cw, ch


def to_screen(px, py, box):
    x0, y0, cw, ch = box
    return (px * SW - x0) / cw * W, (py * SH - y0) / ch * H


def emoji(ch, size):
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=ImageFont.truetype(EMOJI, 109), embedded_color=True)
    return im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)


def hook_card():
    f = ImageFont.truetype(FONT, 52)
    text, emo = HOOK[:-2], emoji(HOOK[-1], 58)
    l, t, r, b = f.getbbox(text)
    pad_x, pad_y = 34, 22
    w, h = r - l + emo.width + 14 + 2 * pad_x, max(b - t, emo.height) + 2 * pad_y
    card = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((10, 14, w + 10, h + 14), 26, fill=(0, 0, 0, 90))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((10, 10, w + 10, h + 10), 26, fill=(255, 255, 255, 245))
    d.text((10 + pad_x - l, 10 + (h - (b - t)) / 2 - t), text, font=f, fill=(20, 20, 20, 255))
    card.alpha_composite(emo, (10 + pad_x + r - l + 14, 10 + (h - emo.height) // 2))
    return card


def bokeh_sprite(r, col):
    im = Image.new("RGBA", (r * 4, r * 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((r, r, 3 * r, 3 * r), fill=col + (255,))
    return im.filter(ImageFilter.GaussianBlur(r * 0.5))


def with_alpha(im, a):
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    return im


random.seed(5)
PALETTE = [(255, 214, 140), (255, 170, 190), (255, 235, 200), (250, 190, 120)]
# soft golden/pink light orbs drifting up along the left and right edges
ORBS = []
for _ in range(10):
    side = random.choice([0, 1])
    ORBS.append(dict(x=random.uniform(20, 190) if side == 0 else random.uniform(890, 1060),
                     y=random.uniform(0, H), sp=random.uniform(25, 60), ph=random.uniform(0, 6.3),
                     spr=bokeh_sprite(random.randint(30, 60), random.choice(PALETTE)),
                     a=random.uniform(0.22, 0.4)))

CARD = hook_card()
LAUGH = emoji("\U0001F923", 150)
BOOM = emoji("\U0001F4A5", 260)
_bf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 150)
_l, _t, _r, _b = _bf.getbbox("BANG!", stroke_width=10)
BANG = Image.new("RGBA", (_r - _l + 4, _b - _t + 4), (0, 0, 0, 0))
ImageDraw.Draw(BANG).text((-_l + 2, -_t + 2), "BANG!", font=_bf, fill=(255, 214, 0, 255),
                          stroke_width=10, stroke_fill=(200, 0, 40, 255))
BANG = BANG.rotate(-8, expand=True, resample=Image.BICUBIC)


def light_leak(t, s):
    """Warm light sweeping diagonally across the frame, about 0.6 s long."""
    k = (t - s) / 0.6
    if not 0 <= k < 1:
        return None
    leak = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(leak)
    cx = -80 + k * (W // 4 + 160)
    for i, col in enumerate([(255, 120, 60), (255, 190, 90), (255, 230, 170)]):
        r = 120 - i * 35
        d.ellipse((cx - r, 120 - r * 1.6, cx + r, 120 + r * 1.6), fill=col + (int(110 * math.sin(math.pi * k)),))
    return leak.filter(ImageFilter.GaussianBlur(28)).resize((W, H), Image.BILINEAR)


def ring(f, x, y, k):
    """Soft expanding ring where she lands."""
    r = 40 + 260 * k
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((x - r, y - r * 0.55, x + r, y + r * 0.55), outline=(255, 255, 255, int(200 * (1 - k))),
                               width=int(14 * (1 - k)) + 2)
    f.alpha_composite(im.filter(ImageFilter.GaussianBlur(2)))


frame_bytes = SW * SH * 3
vign = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(min(255, max(0, (v - 120) * 0.55))))
vign_layer = Image.new("RGBA", (W, H), (0, 0, 0, 255))
vign_layer.putalpha(vign)
# radial mask: clear in the middle, up to ~45% dark at the edges (scaled to 3x frame when used)
SPOT = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(min(150, max(0, (v - 45) * 1.3))))

out = sys.stdout.buffer
i = 0
frozen = None
while True:
    raw = sys.stdin.buffer.read(frame_bytes)
    if len(raw) < frame_bytes:
        break
    t = i / FPS
    src = Image.frombytes("RGB", (SW, SH), raw)
    if t >= FREEZE_T:
        if frozen is None:
            frozen = src
        src = frozen
    box = crop_box(*cam(t), t)
    x0, y0, cw, ch = box
    frame = src.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
    # clarity: two-pass sharpening, fine detail then local contrast
    frame = frame.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))
    frame = frame.filter(ImageFilter.UnsharpMask(radius=6, percent=25, threshold=3)).convert("RGBA")

    frame.alpha_composite(vign_layer)
    for o in ORBS:
        y = (o["y"] - o["sp"] * t) % (H + 200) - 100
        x = o["x"] + 18 * math.sin(t * 0.8 + o["ph"])
        a = o["a"] * (0.6 + 0.4 * math.sin(t * 1.5 + o["ph"]))
        spr = with_alpha(o["spr"], a)
        frame.alpha_composite(spr, (int(x - spr.width / 2), int(y - spr.height / 2)))
    for s in SHOTS:
        leak = light_leak(t, s)
        if leak:
            frame = Image.alpha_composite(frame, leak)
        # 💥 + BANG! on each shot, top-left beside the raised hand, clear of faces
        if s <= t < s + 0.6:
            k = t - s
            a = min(1.0, k / 0.12, (s + 0.6 - t) / 0.12)
            bx, by = BOOM_POS[s]
            sc = 1 + 0.3 * math.sin(math.pi * min(1, k / 0.25)) * (1 - min(1, k / 0.25))
            boom = BOOM.resize((int(BOOM.width * sc * (1 + 0.15 * k)),) * 2, Image.LANCZOS)
            frame.alpha_composite(with_alpha(boom, a), (bx - boom.width // 2, by - boom.height // 2))
            bang = BANG.resize((int(BANG.width * sc), int(BANG.height * sc)), Image.LANCZOS)
            frame.alpha_composite(with_alpha(bang, a), (bx + 130 - bang.width // 2, by - 180 - bang.height // 2))
    for s, px, py in FALLS:
        if s <= t < s + 0.55:
            ring(frame, *to_screen(px, py, box), (t - s) / 0.55)
        if s <= t < s + 0.12:
            frame.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(120 * (1 - (t - s) / 0.12)))))
        if s + 0.35 <= t < s + 1.8:
            k = t - s - 0.35
            a = min(1.0, k / 0.15, (s + 1.8 - t) / 0.25)
            sc = 1 + 0.25 * math.sin(math.pi * min(1, k / 0.3)) * (1 - min(1, k / 0.3))
            em = LAUGH.resize((int(150 * sc), int(150 * sc)), Image.LANCZOS)
            em = with_alpha(em.rotate(8 * math.sin(k * 5), resample=Image.BICUBIC), a)
            frame.alpha_composite(em, (W - 60 - em.width, 300 - em.height // 2))
    # soft spotlight on her for the freeze-frame ending
    if t >= FREEZE_T - 0.3:
        k = min(1.0, (t - FREEZE_T + 0.3) / 0.5)
        bx, by = to_screen(*BABY_FACE, box)
        g = SPOT.resize((W * 3, H * 3))
        spot = g.crop((int(W * 1.5 - bx), int(H * 1.5 - by), int(W * 1.5 - bx) + W, int(H * 1.5 - by) + H))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        layer.putalpha(spot.point(lambda v: int(v * k)))
        frame.alpha_composite(layer)
    a = min(1.0, t / 0.3, (HOOK_END - t) / 0.3)
    frame.alpha_composite(with_alpha(CARD, max(0.0, a)), ((W - CARD.width) // 2, int(H * 0.60)))
    out.write(frame.convert("RGB").tobytes())
    i += 1
