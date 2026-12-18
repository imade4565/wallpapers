#!/usr/bin/env python3
"""Build the plain single-wallpaper post used in the 2026-12-18 split test.

One wallpaper, full bleed at 1080x1620, no phone mockup, no hook text, no
overlay copy. Only the small brand watermark, bottom left, the same mark the
Telegram image carries.

Usage:
  python3 build_plain.py --wall /tmp/cand18/space-w99.jpg --out /downloads/post17/01.jpg

The watermark is inlined rather than imported: build_post9.py runs its own
module body on import and fails when its old batch folder is gone.
"""
import argparse

from PIL import Image, ImageDraw, ImageFont

import build_mockup as bm

W, H = 1080, 1620
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def watermark(im):
    im = im.convert('RGBA')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f1 = ImageFont.truetype(FONT, 34)
    f2 = ImageFont.truetype(FONT, 25)
    x, y = 56, 120
    d.text((x + 2, y + 2), '8K Wallpapers Hub', font=f1, fill=(0, 0, 0, 110))
    d.text((x, y), '8K Wallpapers Hub', font=f1, fill=(255, 255, 255, 205))
    d.text((x + 2, y + 46), '@8kwallpaperhub5', font=f2, fill=(0, 0, 0, 110))
    d.text((x, y + 44), '@8kwallpaperhub5', font=f2, fill=(255, 255, 255, 190))
    return Image.alpha_composite(im, ov).convert('RGB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wall', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--height', type=int, default=1620)
    args = ap.parse_args()

    h = args.height
    im = bm.cover(Image.open(args.wall).convert('RGB'), W, h)
    watermark(im).save(args.out, 'JPEG', quality=92, optimize=True)
    print(args.out, (W, h))


if __name__ == '__main__':
    main()
