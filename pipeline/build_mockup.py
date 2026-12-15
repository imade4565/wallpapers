#!/usr/bin/env python3
"""Build TikTok carousel slides in the phone-mockup format.

Each slide is 1080x1920: the wallpaper as a blurred backdrop, with two iPhone
frames side by side - left showing the wallpaper as a lock screen, right as a
home screen with app icons.

Usage:
  python3 build_mockup.py --walls nature/w77 space/w79 --outdir /downloads/mockup \
      --date "Tuesday 16 December"
Wall files are read from --srcdir as <cat>-<name>.jpg (or <cat>_<name>.jpg).
"""
import argparse
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920

FONT_BOLD = '/usr/local/lib/python3.10/dist-packages/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf'
FONT_REG = '/usr/local/lib/python3.10/dist-packages/matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf'

PHONE_W, PHONE_H = 500, 1018
GAP = 36
TOP = 470
RADIUS = 62


def cover(im, w, h):
    sw, sh = im.size
    scale = max(w / sw, h / sh)
    im = im.resize((max(w, int(sw * scale + 0.5)), max(h, int(sh * scale + 0.5))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def rounded_mask(w, h, r):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m


def status_bar(d, x0, y0, w, small_time=None, f_time=None):
    """Signal bars, wifi, battery on the right; optional time on the left."""
    white = (255, 255, 255, 235)
    # signal bars
    bx = x0 + w - 118
    for i in range(4):
        bh = 5 + i * 3
        d.rounded_rectangle([bx + i * 7, y0 + 12 - bh, bx + i * 7 + 4, y0 + 12], radius=1, fill=white)
    # wifi
    wx = bx + 38
    for i, rr in enumerate((12, 8, 4)):
        d.arc([wx - rr, y0 + 4 + (12 - rr), wx + rr, y0 + 4 + (12 + rr)], 225, 315, fill=white, width=3)
    d.ellipse([wx - 2, y0 + 12, wx + 2, y0 + 16], fill=white)
    # battery
    tx = wx + 20
    d.rounded_rectangle([tx, y0 + 3, tx + 26, y0 + 14], radius=4, outline=white, width=2)
    d.rounded_rectangle([tx + 2, y0 + 5, tx + 20, y0 + 12], radius=2, fill=white)
    d.rectangle([tx + 27, y0 + 6, tx + 29, y0 + 11], fill=white)
    if small_time and f_time:
        d.text((x0 + 34, y0 - 4), small_time, font=f_time, fill=white)


def scrim(im):
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    h = im.size[1]
    for y in range(0, int(h * 0.38)):
        a = int(155 * (1 - y / (h * 0.38)))
        d.line([(0, y), (im.size[0], y)], fill=(0, 0, 0, a))
    for y in range(int(h * 0.86), h):
        a = int(90 * ((y - h * 0.86) / (h * 0.14)))
        d.line([(0, y), (im.size[0], y)], fill=(0, 0, 0, a))
    return Image.alpha_composite(im, ov)


def lock_screen(im, date_text):
    im = scrim(im)
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    status_bar(d, 0, 34, PHONE_W)
    f_date = ImageFont.truetype(FONT_REG, 27)
    size = 178
    while size > 90:
        f_time = ImageFont.truetype(FONT_BOLD, size)
        if d.textlength('9:41', font=f_time) <= PHONE_W * 0.68:
            break
        size -= 4
    tw = d.textlength(date_text, font=f_date)
    d.text(((PHONE_W - tw) / 2 + 2, 120), date_text, font=f_date, fill=(0, 0, 0, 90))
    d.text(((PHONE_W - tw) / 2, 118), date_text, font=f_date, fill=(255, 255, 255, 245))
    t = '9:41'
    tw = d.textlength(t, font=f_time)
    d.text(((PHONE_W - tw) / 2 - 4, 154), t, font=f_time, fill=(0, 0, 0, 85))
    d.text(((PHONE_W - tw) / 2 - 6, 150), t, font=f_time, fill=(255, 255, 255, 250))
    # flashlight and camera buttons
    for cx in (78, PHONE_W - 78):
        d.ellipse([cx - 32, PHONE_H - 152, cx + 32, PHONE_H - 88], fill=(255, 255, 255, 46))
    # flashlight glyph
    cx = 78
    d.rounded_rectangle([cx - 7, PHONE_H - 132, cx + 7, PHONE_H - 108], radius=3, fill=(255, 255, 255, 220))
    d.polygon([(cx - 12, PHONE_H - 140), (cx + 12, PHONE_H - 140), (cx + 8, PHONE_H - 132), (cx - 8, PHONE_H - 132)],
              fill=(255, 255, 255, 220))
    # camera glyph
    cx = PHONE_W - 78
    d.rounded_rectangle([cx - 13, PHONE_H - 134, cx + 13, PHONE_H - 110], radius=4, outline=(255, 255, 255, 220), width=3)
    d.ellipse([cx - 6, PHONE_H - 128, cx + 6, PHONE_H - 116], outline=(255, 255, 255, 220), width=3)
    # home indicator
    d.rounded_rectangle([(PHONE_W - 150) / 2, PHONE_H - 30, (PHONE_W + 150) / 2, PHONE_H - 22], radius=4,
                        fill=(255, 255, 255, 235))
    return Image.alpha_composite(im, ov)


def home_screen(im, small_time):
    base = im.filter(ImageFilter.GaussianBlur(9))
    dark = Image.new('RGBA', base.size, (0, 0, 0, 52))
    base = Image.alpha_composite(base.convert('RGBA'), dark)
    im.paste(base, (0, 0))
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f_small = ImageFont.truetype(FONT_BOLD, 30)
    status_bar(d, 0, 30, PHONE_W, small_time, f_small)

    pad, size, gap = 26, 80, 22
    step = size + gap
    # 2x2 widget
    d.rounded_rectangle([pad, 108, pad + 2 * size + gap, 108 + 2 * size + gap], radius=26, fill=(0, 0, 0, 40))
    d.rounded_rectangle([pad, 108, pad + 2 * size + gap, 108 + 2 * size + gap], radius=26,
                        fill=(255, 255, 255, 34), outline=(255, 255, 255, 105), width=2)
    # icons: row1 col3/col4, row2 col3/col4, row3 all four
    cells = [(2, 0), (3, 0), (2, 1), (3, 1), (0, 2), (1, 2), (2, 2), (3, 2)]
    alphas = [62, 56, 58, 66, 54, 60, 57, 63]
    for (c, r), a in zip(cells, alphas):
        x = pad + c * step
        y = 108 + r * step
        d.rounded_rectangle([x, y, x + size, y + size], radius=19, fill=(0, 0, 0, 40))
        d.rounded_rectangle([x, y, x + size, y + size], radius=19, fill=(255, 255, 255, a),
                            outline=(255, 255, 255, 115), width=2)
    # page dots
    dy = PHONE_H - 176
    for i in range(3):
        cx = PHONE_W / 2 - 22 + i * 22
        col = (255, 255, 255, 230) if i == 0 else (255, 255, 255, 110)
        d.ellipse([cx - 4, dy - 4, cx + 4, dy + 4], fill=col)
    # dock
    d.rounded_rectangle([18, PHONE_H - 148, PHONE_W - 18, PHONE_H - 34], radius=42, fill=(255, 255, 255, 44))
    for i in range(4):
        x = 18 + 34 + i * (size + 26)
        y = PHONE_H - 128
        d.rounded_rectangle([x, y, x + 76, y + 76], radius=18, fill=(0, 0, 0, 40))
        d.rounded_rectangle([x, y, x + 76, y + 76], radius=18, fill=(255, 255, 255, 52),
                            outline=(255, 255, 255, 115), width=2)
    return Image.alpha_composite(im, ov)


def build(wall_path, date_text, small_time='9:41'):
    src = Image.open(wall_path).convert('RGB')
    canvas = cover(src, W, H).filter(ImageFilter.GaussianBlur(30))
    canvas = Image.eval(canvas, lambda v: int(v * 0.5))
    canvas = canvas.convert('RGBA')

    mask = rounded_mask(PHONE_W, PHONE_H, RADIUS)
    xs = [(W - (2 * PHONE_W + GAP)) // 2, (W - (2 * PHONE_W + GAP)) // 2 + PHONE_W + GAP]

    for idx, x in enumerate(xs):
        screen = cover(src, PHONE_W, PHONE_H).convert('RGBA')
        screen = lock_screen(screen, date_text) if idx == 0 else home_screen(screen, small_time)
        canvas.paste(screen, (x, TOP), mask)
        # frame edge
        ov = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        d.rounded_rectangle([x, TOP, x + PHONE_W - 1, TOP + PHONE_H - 1], radius=RADIUS,
                            outline=(255, 255, 255, 150), width=3)
        # dynamic island
        d.rounded_rectangle([x + PHONE_W / 2 - 62, TOP + 16, x + PHONE_W / 2 + 62, TOP + 46], radius=15,
                            fill=(0, 0, 0, 255))
        canvas = Image.alpha_composite(canvas, ov)
    return canvas.convert('RGB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--walls', nargs='+', required=True, help='cat/name pairs, e.g. nature/w77')
    ap.add_argument('--srcdir', default='/tmp/cand')
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--date', default='Tuesday 16 December')
    ap.add_argument('--time', default='9:41')
    ap.add_argument('--height', type=int, default=1920)
    args = ap.parse_args()
    global H, TOP
    H = args.height
    TOP = (H - PHONE_H) // 2
    os.makedirs(args.outdir, exist_ok=True)
    for i, w in enumerate(args.walls, 1):
        cat, name = w.split('/')
        cands = [os.path.join(args.srcdir, f'{cat}-{name}.jpg'), os.path.join(args.srcdir, f'{cat}_{name}.jpg')]
        path = next(p for p in cands if os.path.exists(p))
        img = build(path, args.date, args.time)
        out = os.path.join(args.outdir, f'slide{i}.jpg')
        img.save(out, quality=92)
        print(out, f'{cat}/{name}', img.size)


if __name__ == '__main__':
    main()
