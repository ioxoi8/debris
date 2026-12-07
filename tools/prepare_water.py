#!/usr/bin/env python3
"""Маска воды для глобуса по векторам Natural Earth 1:10m.

Суша = ne_10m_land + ne_10m_minor_islands, затем вычитаются озёра ne_10m_lakes.
Выход: site/tex/water.png (8192×4096, белое = вода), сглаженные края.
Запуск: python3 prepare_water.py land.zip minor_islands.zip lakes.zip [out.png]
"""
import sys, zipfile
from PIL import Image, ImageDraw
sys.path.insert(0, __import__('os').path.dirname(__file__))
from prepare_rivers import read_shp

W, H, SS = 8192, 4096, 2  # 2× суперсэмплинг для мягкого края

def rings(zpath):
    z = zipfile.ZipFile(zpath)
    shp = next(n for n in z.namelist() if n.endswith('.shp'))
    for parts in read_shp(z.read(shp)):
        for ring in parts:
            if len(ring) >= 3: yield ring

def area(r):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1])) / 2

def draw(d, ring, val):
    w, h = W * SS, H * SS
    d.polygon([((x + 180) / 360 * w, (90 - y) / 180 * h) for x, y in ring], fill=val)

def main():
    land, islands, lakes = sys.argv[1:4]
    out = sys.argv[4] if len(sys.argv) > 4 else 'site/tex/water.png'
    im = Image.new('L', (W * SS, H * SS), 255)  # всё вода
    d = ImageDraw.Draw(im)
    for src in (land, islands):
        rs = list(rings(src))
        for r in rs:            # внешние контуры (по часовой, площадь < 0) — суша
            if area(r) < 0: draw(d, r, 0)
        for r in rs:            # дыры — вода
            if area(r) > 0: draw(d, r, 255)
    for r in rings(lakes):
        if area(r) < 0: draw(d, r, 255)
    for r in rings(lakes):      # острова внутри озёр
        if area(r) > 0: draw(d, r, 0)
    im.resize((W, H), Image.BOX).save(out, optimize=True)
    print(out, 'water fraction', sum(im.resize((512, 256)).getdata()) / 255 / (512 * 256))

if __name__ == '__main__':
    main()
