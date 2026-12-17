#!/usr/bin/env python3
"""Build the short vertical wallpaper video (1080x1920, ~12s, 30fps).

One phone in frame on a blurred backdrop of the same wallpaper; the wallpaper
switches every 2 seconds across four beats, with a slow zoom so there is motion
on every frame. Hook line on top, download line at the end.

Usage:
  python3 build_video.py --walls fire/w92 cars/w98 cities/w97 space/w94 \
      --srcdir /tmp/vid14 --outdir /tmp/vid14/frames --hook 'خلفيات 4K'
"""
import argparse
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import build_mockup as bm

W, H = 1080, 1920
FPS = 30
BEAT_S = 2.0
HOLD_TAIL_S = 3.5          # last wallpaper keeps playing while the CTA shows
FADE_FRAMES = 7            # crossfade between beats
ZOOM = 1.08

FONT_AR = '/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf'
FONT_LAT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

PW, PH = 620, 1343
PX, PY = (W - PW) // 2, 288
RADIUS = 74


def cover(im, w, h):
    sw, sh = im.size
    scale = max(w / sw, h / sh)
    im = im.resize((int(sw * scale + 0.5), int(sh * scale + 0.5)), Image.LANCZOS)
    x = (im.size[0] - w) // 2
    y = (im.size[1] - h) // 2
    return im.crop((x, y, x + w, y + h))


def rounded_mask(w, h, r):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m


def backdrop_layer(src):
    big = cover(src, int(W * 1.18), int(H * 1.18)).filter(ImageFilter.GaussianBlur(26))
    big = Image.eval(big, lambda v: int(v * 0.46))
    return big


def screen_layer(src, date_text):
    """Lock screen rendered oversized so the per-frame zoom stays sharp."""
    bm.PHONE_W, bm.PHONE_H = int(PW * 1.3), int(PH * 1.3)
    s = cover(src, bm.PHONE_W, bm.PHONE_H).convert('RGBA')
    s = bm.lock_screen(s, date_text)
    return s.convert('RGB')


def draw_hook(im, hook, size=104, y=104):
    d = ImageDraw.Draw(im)
    ar_part, latin_part = hook.rsplit(' ', 1)
    f_ar = ImageFont.truetype(FONT_AR, size)
    f_lat = ImageFont.truetype(FONT_LAT, int(size * 0.92))
    box_a = d.textbbox((0, 0), ar_part, font=f_ar, direction='rtl')
    box_l = d.textbbox((0, 0), latin_part, font=f_lat)
    wa, wl = box_a[2] - box_a[0], box_l[2] - box_l[0]
    gap = int(size * 0.28)
    total = wa + gap + wl
    xa = (W - total) // 2 - box_a[0]
    xl = xa + box_a[0] + wa + gap - box_l[0]
    ya = y - box_a[1]
    yl = y + (box_a[3] - box_a[1]) - (box_l[3] - box_l[1]) - box_l[1]
    for dx, dy in ((3, 3), (-3, 3), (3, -3), (-3, -3)):
        d.text((xa + dx, ya + dy), ar_part, font=f_ar, fill=(0, 0, 0, 140), direction='rtl')
        d.text((xl + dx, yl + dy), latin_part, font=f_lat, fill=(0, 0, 0, 140))
    d.text((xa, ya), ar_part, font=f_ar, fill=(255, 255, 255, 250), direction='rtl')
    d.text((xl, yl), latin_part, font=f_lat, fill=(255, 255, 255, 250))


def build_overlay(hook):
    """Static RGBA layer: hook, brand watermark, CTA panel."""
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # top wash so the hook always reads
    d = ImageDraw.Draw(ov)
    for y in range(0, 320):
        a = int(150 * (1 - y / 320))
        d.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    draw_hook(ov, hook)

    # brand watermark, bottom left
    f_b = ImageFont.truetype(FONT_LAT, 30)
    f_h = ImageFont.truetype(FONT_LAT, 24)
    d.text((44, H - 96), '8K Wallpapers Hub', font=f_b, fill=(255, 255, 255, 215))
    d.text((44, H - 58), '@8kwallpaperhub5', font=f_h, fill=(255, 255, 255, 190))
    return ov


def build_cta():
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    y0 = PY + PH + 34
    d.rounded_rectangle([90, y0, W - 90, y0 + 132], radius=34, fill=(0, 0, 0, 165),
                        outline=(255, 255, 255, 70), width=2)
    f = ImageFont.truetype(FONT_AR, 56)
    txt = 'حمّل التطبيق من البايو'
    bb = d.textbbox((0, 0), txt, font=f, direction='rtl')
    d.text(((W - (bb[2] - bb[0])) // 2 - bb[0], y0 + 36), txt, font=f,
           fill=(255, 255, 255, 250), direction='rtl')
    return ov


def phone_overlay():
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # soft shadow
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.rounded_rectangle([PX - 16, PY - 16, PX + PW + 16, PY + PH + 16], radius=RADIUS + 12,
                         fill=(0, 0, 0, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    ov = Image.alpha_composite(ov, sh)
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle([PX, PY, PX + PW - 1, PY + PH - 1], radius=RADIUS,
                        outline=(255, 255, 255, 165), width=4)
    d.rounded_rectangle([PX + PW / 2 - 74, PY + 18, PX + PW / 2 + 74, PY + 54], radius=18,
                        fill=(0, 0, 0, 255))
    return ov


def crop_zoom(im, z, cx=0.5, cy=0.5):
    w, h = im.size
    cw, ch = int(w / z), int(h / z)
    x = int((w - cw) * cx)
    y = int((h - ch) * cy)
    return im.crop((x, y, x + cw, y + ch)).resize((im.size[0] if im.size[0] == W else PW,
                                                   im.size[1] if im.size[0] == W else PH),
                                                  Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--walls', nargs='+', required=True, help='cat/name pairs')
    ap.add_argument('--srcdir', default='/tmp/vid14')
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--date', default='Thursday 17 December')
    ap.add_argument('--hook', default='خلفيات 4K')
    ap.add_argument('--video', default='/downloads/video14/post14-video.mp4')
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    paths = []
    for w in args.walls:
        cat, name = w.split('/')
        cands = [os.path.join(args.srcdir, f'{cat}-{name}.jpg'), os.path.join(args.srcdir, f'{cat}_{name}.jpg')]
        paths.append(next(p for p in cands if os.path.exists(p)))
    srcs = [Image.open(p).convert('RGB') for p in paths]

    backs = [backdrop_layer(s) for s in srcs]
    screens = [screen_layer(s, args.date) for s in srcs]
    mask = rounded_mask(PW, PH, RADIUS)
    pov = phone_overlay()
    govy = build_overlay(args.hook)
    ctav = build_cta()

    total_s = BEAT_S * len(srcs) + HOLD_TAIL_S
    frames = int(round(total_s * FPS))
    cta_from = int((total_s - 2.4) * FPS)
    print(f'{frames} frames, {total_s:.1f}s')

    def render(idx, t_in_beat):
        z = 1.0 + (ZOOM - 1.0) * min(1.0, t_in_beat / BEAT_S)
        back = backs[idx]
        bw, bh = back.size
        cw, ch = int(W / z * 1.0), int(H / z * 1.0)
        cw = min(cw, bw); ch = min(ch, bh)
        x = (bw - cw) // 2
        y = (bh - ch) // 2
        frame = back.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS).convert('RGBA')
        sc = screens[idx]
        sw, sh = sc.size
        scw, sch = int(PW / z * 1.3), int(PH / z * 1.3)
        scw = min(scw, sw); sch = min(sch, sh)
        sx = (sw - scw) // 2
        sy = (sh - sch) // 2
        scr = sc.crop((sx, sy, sx + scw, sy + sch)).resize((PW, PH), Image.LANCZOS)
        frame.paste(scr, (PX, PY), mask)
        frame = Image.alpha_composite(frame, pov)
        return frame

    for f in range(frames):
        t = f / FPS
        beat = min(int(t // BEAT_S), len(srcs) - 1)
        t_in = t - beat * BEAT_S
        frame = render(beat, t_in)
        # crossfade into the next beat
        if beat + 1 < len(srcs):
            until_next = (beat + 1) * BEAT_S - t
            if until_next < FADE_FRAMES / FPS:
                nxt = render(beat + 1, 0.0)
                a = 1.0 - (until_next / (FADE_FRAMES / FPS))
                frame = Image.blend(frame, nxt, a)
        frame = Image.alpha_composite(frame, govy)
        if f >= cta_from:
            frame = Image.alpha_composite(frame, ctav)
        frame.convert('RGB').save(os.path.join(args.outdir, f'f{f:04d}.jpg'), quality=92)
        if f % 60 == 0:
            print('frame', f)

    os.makedirs(os.path.dirname(args.video), exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS),
                    '-i', os.path.join(args.outdir, 'f%04d.jpg'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
                    '-preset', 'medium', '-movflags', '+faststart', args.video], check=True)
    print('video', args.video, os.path.getsize(args.video))


if __name__ == '__main__':
    main()
