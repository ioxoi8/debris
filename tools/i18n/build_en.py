"""Собирает site/data/en.json — словарь «русская фраза → английская» для английской версии интерфейса.

Как устроено: интерфейс написан по-русски; при языке EN страница грузит en.json и переводит готовый DOM
(MutationObserver, функция trText в src/index.html): сначала фраза целиком, затем куски (числа между ними
остаются), затем единицы измерения, месяцы, предлоги перед числами и стороны света.

Добавить перевод новой строки:
  1. python tools/i18n/extract2.py — покажет русские строки из кода, которых ещё нет в en.json;
  2. добавить пары в tr6.py (словарь D) или новый файл trN.py с D = {...};
  3. python tools/i18n/build_en.py
strings.json + tr1..tr5.py — исходный список строк (по порядку) и переводы к нему (None — не переводить:
поисковые синонимы, список городов и т. п.).
"""
import json, os, re, glob
H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(H)), 'site', 'data', 'en.json')
s = json.load(open(os.path.join(H, 'strings.json'), encoding='utf-8'))
T = []
for f in ['tr1.py', 'tr2.py', 'tr3.py', 'tr4.py', 'tr5.py']:
    g = {}; exec(open(os.path.join(H, f), encoding='utf-8').read(), g); T += g['T']
assert len(T) == len(s), (len(T), len(s))
d = {}
for ru, en in zip(s, T):
    if en is None: continue
    k = ru.split('>')[-1].strip() if '>' in ru else ru.strip()
    if not k or any(c in k for c in '"<=') or not re.search('[А-Яа-яЁё]', k): continue
    d.setdefault(k, en.strip())
for f in sorted(glob.glob(os.path.join(H, 'tr*.py'))):
    g = {}; exec(open(f, encoding='utf-8').read(), g)
    for k, v in g.get('D', {}).items(): d[k] = v
json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(d), 'фраз ->', OUT)
