#!/usr/bin/env python3
"""Собирает site/index.html из src/index.html: подставляет размеры файлов для индикатора загрузки."""
import json, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site = os.path.join(root, 'site')
import base64, shutil
# хостинг артефактов не отдаёт .bin/.tsv — кладём бинарник как base64-текст, имена как .txt
open(os.path.join(site, 'data', 'objects.b64.txt'), 'w').write(base64.b64encode(open(os.path.join(site, 'data', 'objects.bin'), 'rb').read()).decode())
shutil.copyfile(os.path.join(site, 'data', 'names.tsv'), os.path.join(site, 'data', 'names.txt'))
# описания серий и известных объектов (карточка на глобусе и tools/build_pages.py)
shutil.copyfile(os.path.join(root, 'src', 'series.json'), os.path.join(site, 'data', 'series.json'))
# индикатор загрузки считает только первую волну; 8K, облака, реки и имена грузятся в фоне
files = ['data/meta.json', 'data/objects.b64.txt', 'data/stars.json', 'tex/day.jpg', 'tex/night.jpg', 'tex/water.png']
man = {f: os.path.getsize(os.path.join(site, f)) for f in files}
src = open(os.path.join(root, 'src', 'index.html'), encoding='utf-8').read()
open(os.path.join(site, 'index.html'), 'w', encoding='utf-8').write(src.replace('__MANIFEST__', json.dumps(man)))
print('built', sum(man.values()), 'bytes of assets')
