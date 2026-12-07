"""Ночная карта 16K из тайлов NASA Black Marble 2016 Color (500 м, 8 кусков A1..D2).

    python3 tools/prepare_night.py <папка с BlackMarble_2016_A1.jpg ... D2.jpg> site/tex/night16k.png

Тайлы: столбцы A..D — долгота −180…−90…0…90…180, строки 1 (север) и 2 (юг), каждый 90°×90°.
Годится любое квадратное разрешение тайла ≥ 4096 (оригинал 21600; уменьшенные копии 8000 тоже подходят).

Хранится яркость огней (один канал), как в night8k.webp: синяя «лунная» подложка вычитается
    v = clip(max(R − 0.62·B, (min(RGB) − 150)·2.5) / 150, 0, 1)
и затем кривая v**0.75 — подобрана так, чтобы карта, уменьшенная до 7680×3840, совпадала со старой
night8k.webp (сделанной из глобальной карты NASA 13500×6750): средняя яркость огней 0.98 от старой,
насыщенных пикселей 3% (у старой 5%). Цвет огней считает шейдер.
Выход PNG: WebP не поддерживает стороны больше 16383 пикселей.
"""
import os, sys
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
SIDE = 4096          # 4 × 4096 = 16384 по ширине
GAMMA = 0.75


def tile_lum(path, side=SIDE):
    im = Image.open(path)
    im.draft('RGB', (side, side))            # JPEG: быстрое уменьшение в 2/4/8 раз при чтении
    im = im.convert('RGB')
    hi = im.size[0]
    a = np.asarray(im).astype(np.float32)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    v = np.maximum(R - .62 * B, (np.minimum(np.minimum(R, G), B) - 150) * 2.5) / 150
    v = np.clip(v, 0, 1).astype(np.float32)
    del a, R, G, B
    if hi != side:
        v = np.asarray(Image.fromarray(v, 'F').resize((side, side), Image.BOX if hi % side == 0 else Image.LANCZOS))
    return np.clip(v, 0, 1)


def main(src, out):
    full = np.zeros((SIDE * 2, SIDE * 4), np.float32)
    for r, row in enumerate('12'):
        for c, col in enumerate('ABCD'):
            p = os.path.join(src, f'BlackMarble_2016_{col}{row}.jpg')
            if not os.path.exists(p):
                sys.exit(f'нет файла {p}')
            full[r * SIDE:(r + 1) * SIDE, c * SIDE:(c + 1) * SIDE] = tile_lum(p)
            print(col + row, 'ok', flush=True)
    g = np.power(full, GAMMA)
    Image.fromarray((g * 255 + .5).astype(np.uint8), 'L').save(out, optimize=True)
    print('записано', out, os.path.getsize(out) // 1024, 'КБ')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
