import os, shutil
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
ARFONT = '/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf'
WALLS = '/downloads/d1214/app/walls'
TIK = '/downloads/d1214/tiktok'
OUT = '/downloads/posts/post9'
os.makedirs(TIK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

picks = ['abstract/w89', 'space/w80', 'fire/w76', 'animals/w80', 'cities/w79', 'nature/w80']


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


for p in picks:
    cat, w = p.split('/')
    im = Image.open(f'{WALLS}/{cat}/{w}.jpg').convert('RGB')
    watermark(im.resize((1080, 1920), Image.LANCZOS)).save(
        f'{TIK}/{cat}_{w}.jpg', 'JPEG', quality=92, optimize=True)


def cover(bg, out):
    im = Image.open(bg).convert('RGB').resize((1080, 1920), Image.LANCZOS)
    ov = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(760):
        a = int(200 * (1 - y / 760))
        d.line([(0, y), (1080, y)], fill=(0, 0, 0, a))
    for y in range(1450, 1700):
        a = int(150 * ((y - 1450) / 250))
        d.line([(0, y), (1080, y)], fill=(0, 0, 0, a))
    im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
    d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(FONT, 300)
    f2 = ImageFont.truetype(FONT, 112)
    f3 = ImageFont.truetype(FONT, 54)
    f4 = ImageFont.truetype(FONT, 52)

    def txt(xy, t, f, fill=(255, 255, 255)):
        d.text((xy[0] + 6, xy[1] + 6), t, font=f, fill=(0, 0, 0))
        d.text(xy, t, font=f, fill=fill)

    w = d.textlength('8K', font=f1)
    txt(((1080 - w) // 2, 260), '8K', f1)
    w = d.textlength('WALLPAPERS', font=f2)
    txt(((1080 - w) // 2, 640), 'WALLPAPERS', f2)
    hook = 'NEW WALLPAPER EVERY DAY'
    w = d.textlength(hook, font=f4)
    txt(((1080 - w) // 2, 1490), hook, f4)
    d.line([(340, 1620), (740, 1620)], fill=(255, 255, 255), width=26)
    d.polygon([(740, 1560), (900, 1620), (740, 1680)], fill=(255, 255, 255))
    w = d.textlength('SWIPE', font=f3)
    txt(((1080 - w) // 2, 1800), 'SWIPE', f3)
    im.save(out, 'JPEG', quality=92, optimize=True)


def ar_draw(d, text, y, size, fill=(255,255,255), fontpath='/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf'):
    f = ImageFont.truetype(fontpath, size)
    bb = d.textbbox((0, 0), text, font=f, direction='rtl', language='ar')
    w = bb[2] - bb[0]
    d.text(((1080 - w) // 2 - bb[0], y), text, font=f, fill=fill, direction='rtl', language='ar')


def cta(out):
    im = Image.new('RGB', (1080, 1920), (8, 8, 10))
    d = ImageDraw.Draw(im)
    bx, by, bs = 420, 230, 240
    d.rounded_rectangle([bx, by, bx + bs, by + bs], radius=48, fill=(18, 18, 22), outline=(120, 90, 255), width=4)
    fb = ImageFont.truetype(FONT, 104)
    w = d.textlength('8K', font=fb)
    d.text((bx + (bs - w) // 2, by + 45), '8K', font=fb, fill=(255, 255, 255))
    fs = ImageFont.truetype(FONT, 20)
    w = d.textlength('WALLPAPERS HUB', font=fs)
    d.text((bx + (bs - w) // 2, by + 170), 'WALLPAPERS HUB', font=fs, fill=(180, 170, 255))

    f1 = ImageFont.truetype(FONT, 96)
    f3 = ImageFont.truetype(FONT, 44)
    f4 = ImageFont.truetype(FONT, 46)

    def c(t, y, f, fill=(255, 255, 255)):
        w = d.textlength(t, font=f)
        d.text(((1080 - w) // 2, y), t, font=f, fill=fill)

    c('SAVE + FOLLOW', 560, f1)
    ar_draw(d, 'سجل وتابع', 680, 88)
    c('@8kwallpaperhub5', 890, f3, (170, 170, 180))
    c('Want the wallpapers', 1010, f4)
    c('without watermark?', 1070, f4)
    c('Get our app - link in bio', 1160, f4, (255, 210, 90))
    ar_draw(d, 'بغيتي الخلفيات بلا علامة مائية؟', 1290, 50)
    ar_draw(d, 'دخل للتطبيق ديالنا، الرابط فالبايو', 1370, 50, (255, 210, 90))
    im.save(out, 'JPEG', quality=92, optimize=True)


cover(f'{TIK}/abstract_w89.jpg', f'{OUT}/s1.jpg')
for i, p in enumerate(picks[1:], 2):
    cat, w = p.split('/')
    shutil.copy(f'{TIK}/{cat}_{w}.jpg', f'{OUT}/s{i}.jpg')
cta(f'{OUT}/s7.jpg')
print('post9', sorted(os.listdir(OUT)))
