"""Месячные дневные карты Земли из NASA Blue Marble: Next Generation w/ Topography (2004).

    python3 tools/prepare_months.py <папка с world.topo.2004MM.3x21600x10800.jpg> site/tex

Вход: 12 файлов 21600×10800 (вариант «w/ Topography», без «and Bathymetry» — у нынешней
карты океан одного цвета). Источник: https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/
Выход:
  tex/m/MM.webp     7680×3840 — для качества «Высокое» и «Ультра»
  tex/m/MM_4k.webp  4096×2048 — для «Низкое» и «Среднее»
  tex/day.jpg       4096×2048 — стартовая карта (июль), теперь из того же источника, что и 8K
Морского льда на этих картах нет — его по-прежнему рисует модель в шейдере (таблица SEA).
"""
import os, sys
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def main(src, tex):
    os.makedirs(os.path.join(tex, 'm'), exist_ok=True)
    for m in range(1, 13):
        p = os.path.join(src, f'world.topo.2004{m:02d}.3x21600x10800.jpg')
        if not os.path.exists(p):
            sys.exit(f'нет файла {p}')
        im = Image.open(p)
        im.draft('RGB', (10800, 5400))          # JPEG: читается сразу в 2 раза меньше
        im = im.convert('RGB')
        if im.size[0] < 7680:
            sys.exit(f'{p}: мало пикселей {im.size}')
        big = im.resize((7680, 3840), Image.LANCZOS)
        big.save(os.path.join(tex, 'm', f'{m:02d}.webp'), quality=88, method=6)
        small = im.resize((4096, 2048), Image.LANCZOS)
        small.save(os.path.join(tex, 'm', f'{m:02d}_4k.webp'), quality=86, method=6)
        if m == 7:
            small.save(os.path.join(tex, 'day.jpg'), quality=88, optimize=True)
        print(f'{m:02d}', os.path.getsize(os.path.join(tex, 'm', f'{m:02d}.webp')) // 1024, 'КБ /',
              os.path.getsize(os.path.join(tex, 'm', f'{m:02d}_4k.webp')) // 1024, 'КБ', flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
