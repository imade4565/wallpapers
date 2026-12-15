"""Image processor for the 8K Wallpapers Hub nightly batch.

Rebuilt 2026-12-15 (original process1210.py lost in a workspace reset).
Reads the generated PNGs named in the batch tsv, writes 2160x3840 q82 fulls and
480x854 q70 thumbs into /downloads/d<DATE>/, writes index.json, and builds
contact sheets in /tmp/sheets for vetting.

Usage:
  python3 process.py --batch /tmp/g20261215/p.tsv --src /downloads --outdir /downloads/d20261215 \
      --sheets /tmp/sheets
"""
import argparse
import json
import os

from PIL import Image, ImageDraw


def fit(im, W, H):
    im = im.convert('RGB')
    w, h = im.size
    tgt = W / H
    if abs(w / h - tgt) > 0.005:
        if w / h > tgt:
            nw = int(h * tgt)
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w / tgt)
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return im.resize((W, H), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', required=True)
    ap.add_argument('--src', default='/downloads')
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--sheets', default='/tmp/sheets')
    args = ap.parse_args()

    walls = f'{args.outdir}/app/walls'
    rows = [l.rstrip('\n').split('\t') for l in open(args.batch) if l.strip()]
    idx, missing = [], []
    for rid, cat, w, _prompt in rows:
        f = f'{args.src}/{rid}.png'
        if not os.path.exists(f):
            missing.append(rid)
            continue
        im = Image.open(f)
        full = fit(im, 2160, 3840)
        os.makedirs(f'{walls}/{cat}', exist_ok=True)
        os.makedirs(f'{walls}/thumbs/{cat}', exist_ok=True)
        fp = f'{walls}/{cat}/w{w}.jpg'
        full.save(fp, 'JPEG', quality=82, optimize=True)
        th = full.resize((480, 854), Image.LANCZOS)
        tp = f'{walls}/thumbs/{cat}/w{w}.jpg'
        th.save(tp, 'JPEG', quality=70, optimize=True)
        idx.append({'idx': rid, 'cat': cat, 'w': int(w), 'full': fp, 'thumb': tp})

    json.dump(idx, open(f'{args.outdir}/index.json', 'w'), indent=1)
    os.makedirs(args.sheets, exist_ok=True)
    for s in range(0, len(idx), 24):
        ch = idx[s:s + 24]
        W, H, cols = 200, 356, 6
        rws = (len(ch) + cols - 1) // cols
        sh = Image.new('RGB', (cols * W, rws * (H + 16)), 'white')
        d = ImageDraw.Draw(sh)
        for k, e in enumerate(ch):
            sh.paste(Image.open(e['thumb']).resize((W, H)), ((k % cols) * W, (k // cols) * (H + 16)))
            d.text(((k % cols) * W + 4, (k // cols) * (H + 16) + H + 2), f"{e['cat']}_w{e['w']}", fill='black')
        sh.save(f'{args.sheets}/s{s // 24}.jpg', quality=88)

    print('processed', len(idx), 'missing', len(missing), missing[:10])


if __name__ == '__main__':
    main()
