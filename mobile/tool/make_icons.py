"""Render the Euphoria Health logo (web/public/favicon.svg) to app icon PNGs."""
import json, os, sys
from PIL import Image, ImageDraw

ROOT = sys.argv[1]  # mobile/
S = 2048  # master size
C0, C1 = (0x25, 0x45, 0xF5), (0xEC, 0x48, 0x99)
PTS = [(8, 17), (12, 17), (14, 12), (18, 22), (20, 17), (24, 17)]


def gradient(n):
    g = Image.new('RGB', (n, n))
    px = []
    for y in range(n):
        for x in range(n):
            t = (x + y) / (2 * (n - 1))
            px.append(tuple(round(a + (b - a) * t) for a, b in zip(C0, C1)))
    g.putdata(px)
    return g


def pulse(img, scale, off, width):
    d = ImageDraw.Draw(img)
    pts = [(off + x * scale, off + y * scale) for x, y in PTS]
    d.line(pts, fill='white', width=round(width), joint='curve')
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill='white')


grad = gradient(256).resize((S, S), Image.BICUBIC)


def master(shape):
    """shape: square (iOS, opaque), rounded (Android legacy / splash), circle."""
    img = grad.convert('RGBA')
    pulse(img, S / 32, 0, 2.4 * S / 32)
    if shape == 'square':
        return img.convert('RGB')
    mask = Image.new('L', (S, S), 0)
    md = ImageDraw.Draw(mask)
    if shape == 'rounded':
        md.rounded_rectangle([0, 0, S - 1, S - 1], radius=round(9 * S / 32), fill=255)
    else:
        md.ellipse([0, 0, S - 1, S - 1], fill=255)
    img.putalpha(mask)
    return img


def save(img, size, path, pad=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    inner = size - 2 * pad
    out = img.resize((inner, inner), Image.LANCZOS)
    if pad:
        canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        canvas.paste(out, (pad, pad), out)
        out = canvas
    out.save(path, optimize=True)


sq, rd, ci = master('square'), master('rounded'), master('circle')
res = os.path.join(ROOT, 'android/app/src/main/res')
for dpi, px in {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
    pad = round(px * 4 / 48)  # legacy icons keep the 4dp margin of the 48dp grid
    save(rd, px, f'{res}/mipmap-{dpi}/ic_launcher.png', pad)
    save(ci, px, f'{res}/mipmap-{dpi}/ic_launcher_round.png', pad)

store = os.path.join(ROOT, 'store')
save(sq, 512, f'{store}/play-icon-512.png')
save(sq, 1024, f'{store}/app-store-icon-1024.png')

ios = os.path.join(ROOT, 'ios/Runner/Assets.xcassets')
contents = json.load(open(f'{ios}/AppIcon.appiconset/Contents.json'))
for im in contents['images']:
    pt = float(im['size'].split('x')[0])
    px = round(pt * int(im['scale'][0]))
    save(sq, px, f"{ios}/AppIcon.appiconset/{im['filename']}")
for scale, suffix in ((1, ''), (2, '@2x'), (3, '@3x')):
    save(rd, 96 * scale, f'{ios}/LaunchImage.imageset/LaunchImage{suffix}.png')
print('ok')
