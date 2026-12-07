#!/usr/bin/env python3
"""Debris Globe — сборка компактного каталога из GCAT (J. McDowell).

Входные файлы (папка data/ или пути аргументами):
  satcat.tsv      https://planet4589.org/space/gcat/tsv/cat/satcat.tsv        — все объекты, даты запуска/схода
  currentcat.tsv  https://planet4589.org/space/gcat/tsv/derived/currentcat.tsv — текущие орбиты и категория A/P/R/C/D
  active.tsv      https://planet4589.org/space/gcat/tsv/derived/active.tsv     — работающие спутники: назначение, сектор, долгота GEO

Выход (папка site/data/):
  objects.bin  — числовые поля (см. LAYOUT ниже), little-endian
  names.tsv    — строка на объект: имя, COSPAR, оператор, страна, масса, флаги, наибольший размер в м (длина/диаметр/размах по GCAT)
  meta.json    — дата обновления, число объектов, словари кодов

Запуск:  python3 prepare_gcat.py [data_dir] [out_dir]
"""
import json, os, struct, sys, datetime, re, math

DATA = sys.argv[1] if len(sys.argv) > 1 else 'data'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'site/data'

def load(fn):
    rows, upd = [], ''
    with open(fn, encoding='utf-8', errors='replace') as f:
        hdr = f.readline().lstrip('#').rstrip('\n').split('\t')
        for line in f:
            if line.startswith('#'):
                if 'Updated' in line: upd = line[1:].strip()
                continue
            p = line.rstrip('\n').split('\t')
            p += [''] * (len(hdr) - len(p))
            rows.append(dict(zip(hdr, (x.strip() for x in p))))
    return rows, upd

MON = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
def yearfrac(s):
    """'1957 Dec  1 1000?' -> 1957.915…  ; '-' -> None"""
    if not s or s.startswith('-'): return None
    m = re.match(r'(\d{4})(?:\s+([A-Z][a-z]{2}))?(?:\s+(\d{1,2}))?(?:\s+(\d{2})(\d{2}))?', s)
    if not m: return None
    y = int(m.group(1)); mo = MON.get(m.group(2), 1); d = int(m.group(3) or 1)
    hh = int(m.group(4) or 0); mm = int(m.group(5) or 0)
    try:
        t = datetime.datetime(y, mo, d, min(hh, 23), min(mm, 59))
    except ValueError:
        t = datetime.datetime(y, mo, 1)
    t0 = datetime.datetime(y, 1, 1); t1 = datetime.datetime(y + 1, 1, 1)
    return y + (t - t0).total_seconds() / (t1 - t0).total_seconds()

def num(s):
    try: return float(s.replace('?', ''))
    except Exception: return None

CATS = ['active', 'dead', 'rocket', 'debris', 'unknown']
CAT_OF = {'A': 0, 'P': 1, 'R': 2, 'C': 3, 'D': 3, 'Z': 4}
COUNTRIES = ['США', 'Россия/СССР', 'Китай', 'Европа', 'Индия', 'Япония', 'Канада', 'Южная Корея', 'Международные', 'Прочие']
EUROPE = set('F D I UK E NL S FI PL GR L B DK AT CH N P IRL CZ HU LT LV EE SK SI BG RO HR LU MC'.split())
def country(st):
    if st in ('US',): return 0
    if st in ('RU', 'SU'): return 1
    if st in ('CN', 'HK'): return 2
    if st in EUROPE or st.startswith('I-E') or st in ('I-ESA', 'I-EU', 'I-EUM', 'CSSR', 'CSFR', 'HKUK'): return 3
    if st == 'IN': return 4
    if st == 'J': return 5
    if st == 'CA': return 6
    if st == 'KR': return 7
    if st.startswith('I-'): return 8   # Intelsat, Inmarsat, Arabsat, NATO и др. (европейские I-E… — выше)
    return 9
ORBITS = ['LEO', 'MEO', 'GEO', 'HEO']
def orbit_class(op, peri, apo):
    base = (op or '-').split('/')[0]
    sub = op.split('/')[1] if op and '/' in op else ''
    if base in ('LLEO', 'LEO'): c = 0
    elif base == 'MEO': c = 1
    elif base == 'GEO': c = 2
    elif base in ('HEO', 'GTO', 'VHEO', 'SO', 'DSO'): c = 3
    else:
        if apo is None: c = 0
        elif apo < 2000: c = 0
        elif peri is not None and peri > 34500 and apo < 37000: c = 2
        elif apo < 34500: c = 1
        else: c = 3
    # /P — полярная, /S — солнечно-синхронная, но только у низких орбит: у GEO суффикс /S значит «стационарная», /D — дрейф, /I — наклонная
    polar = 1 if sub in ('P', 'S') and base in ('LLEO', 'LEO') else 0
    return c | (polar << 4)
# Спутниковые группировки: (название, раздел, правило). Раздел — подзаголовок в интерфейсе.
MEGA_DEF = [
    ('Starlink', 'Интернет', lambda n, pl, o: n.startswith('starlink')),
    ('OneWeb', 'Интернет', lambda n, pl, o: n.startswith('oneweb')),
    ('Kuiper', 'Интернет', lambda n, pl, o: n.startswith('kuiper')),
    ('Qianfan', 'Интернет', lambda n, pl, o: 'qianfan' in n),
    # не по оператору ZXW (China SatNet): у него же числятся «Шиянь-33» и два «Яогань» — они не часть Guowang
    ('Guowang', 'Интернет', lambda n, pl, o: n.startswith('whdw') or 'guowang' in n or 'hulianwang' in n or n.startswith('xingwang') or 'xingwang digui' in pl or pl.startswith('whjsw')),
    ('Рассвет', 'Интернет', lambda n, pl, o: n.startswith('rassvet')),
    ('O3b (SES)', 'Интернет', lambda n, pl, o: n.startswith('o3b')),
    ('AST SpaceMobile', 'Интернет', lambda n, pl, o: 'spacemobile' in n or 'bluebird' in pl or o == 'ASTS'),
    ('Iridium', 'Связь и IoT', lambda n, pl, o: n.startswith('iridium') and 'mfs' not in n),  # Iridium MFS 1/2 — китайские макеты 1997 г.
    ('Globalstar', 'Связь и IoT', lambda n, pl, o: n.startswith('globalstar')),
    ('Orbcomm', 'Связь и IoT', lambda n, pl, o: n.startswith('orbcomm')),
    ('Гонец', 'Связь и IoT', lambda n, pl, o: 'gonets' in n or 'gonets' in pl),
    ('Tianqi', 'Связь и IoT', lambda n, pl, o: 'tianqi' in n),
    ('Kinéis', 'Связь и IoT', lambda n, pl, o: n.startswith('kineis')),
    ('Geely', 'Связь и IoT', lambda n, pl, o: 'geely' in n or pl.startswith('geesat')),
    ('Sitro-AIS (Россия)', 'Связь и IoT', lambda n, pl, o: n.startswith('sitro')),
    ('GPS', 'Навигация', lambda n, pl, o: n.startswith('navstar') or n.startswith('gps ') or pl.startswith('navstar')),
    ('ГЛОНАСС', 'Навигация', lambda n, pl, o: 'uragan' in pl or 'glonass' in n or 'glonass' in pl),
    ('Galileo', 'Навигация', lambda n, pl, o: ('galileo' in n and o != 'JPL' and 'GSFC' not in o) or n.startswith('giove')),
    ('BeiDou', 'Навигация', lambda n, pl, o: 'beidou' in n or 'beidou' in pl or 'compass' in pl),
    ('Planet', 'Наблюдение Земли', lambda n, pl, o: o.startswith('PLA') and ('flock' in n or 'dove' in n or 'skysat' in n or 'pelican' in n or 'tanager' in n)),
    ('Jilin-1', 'Наблюдение Земли', lambda n, pl, o: 'jilin' in n or 'jilin' in pl),
    ('ICEYE', 'Наблюдение Земли', lambda n, pl, o: 'iceye' in n),
    ('Spire', 'Наблюдение Земли', lambda n, pl, o: 'lemur' in n or 'lemur' in pl),
    ('HawkEye 360', 'Наблюдение Земли', lambda n, pl, o: o == 'HE360'),
    ('Yaogan (Китай)', 'Военные', lambda n, pl, o: n.startswith('yaogan')),  # не «Aman Zhineng Yaogan-1» (Оман)
    ('NRO (США)', 'Военные', lambda n, pl, o: o.startswith('NRO')),  # Национальное управление военно-космической разведки США
    ('SDA (США)', 'Военные', lambda n, pl, o: o == 'SDA'),
    ('Shiyan (Китай)', 'Испытательные', lambda n, pl, o: n.startswith('shiyan')),  # официально — технологические эксперименты
    # добавлены 06.12 в конец списка, чтобы номера прежних группировок (и старые ссылки) не сдвинулись;
    # в интерфейсе кнопки собираются по разделам, так что порядок здесь на вид не влияет
    ('IRIDE (Италия)', 'Наблюдение Земли', lambda n, pl, o: n.startswith('iride')),
    ('Yunyao', 'Метео и климат', lambda n, pl, o: 'yunyao' in n or 'yunyao' in pl or o.endswith('YYAO')),
    ('Tianmu', 'Метео и климат', lambda n, pl, o: 'tianmu' in n or 'tianmu' in pl or o == 'TIANMU'),
    ('Yunhai', 'Метео и климат', lambda n, pl, o: n.startswith('yunhai')),
    ('Weili (Centispace)', 'Навигация', lambda n, pl, o: n.startswith('weili') or o == 'CENTI'),
]
# номер группировки хранится байтом, а маска в шейдере — 4 × 32 бита: не больше 128 записей вместе с «Не в группировке» и «Другие»
assert len(MEGA_DEF) + 2 <= 128, 'слишком много группировок для маски uMmega[4]'
MEGA = ['Не в группировке'] + [m[0] for m in MEGA_DEF] + ['Другие группировки']
MEGA_SECTIONS = [m[1] for m in MEGA_DEF]
# Серия / тип аппарата для описаний и моделей в карточке (8-й столбец names.tsv). Порядок важен: первое совпадение.
SERIES_RULES = [
    ('gonets',      'pl', r'^Gonets'),
    ('strela1',     'bus', r'^Strela-1'), ('strela1', 'pl', r'^Strela-1'),
    ('strela2',     'bus', r'^Strela-2'), ('strela2', 'pl', r'^Strela-2'),
    ('strela3',     'bus', r'^Strela-3'), ('strela3', 'pl', r'^Strela-3'),
    ('parus',       'pl', r'^Parus'), ('tsikada', 'pl', r'^Tsikada'),
    ('molniya',     'pl', r'^Molniya'), ('meteor', 'pl', r'^Meteor'), ('oko', 'pl', r'^Oko\b'),
    ('usa',         'bus', r'^Buk reactor'),
    ('oneweb',      'nm', r'^OneWeb'),
    ('globalstar2', 'pl', r'^Globalstar-2'), ('globalstar1', 'pl', r'^Globalstar'),
    ('iridiumnext', 'pl', r'^Iridium Next'), ('iridium1', 'pl', r'^Iridium SV'),
    ('orbcomm',     'pl', r'^Orbcomm'),
    ('o3bm',        'pl', r'^O3b mPOWER'), ('o3b', 'pl', r'^O3b'),
    ('starshield',  'pl', r'^Starshield'), ('starlink', 'pl', r'^Starlink'),
    ('kuiper',      'pl', r'^(Kuiper|Amazon Leo)'), ('kuiper', 'bus', r'^Kuiper'),
    ('qianfan',     'pl', r'^Qianfan'), ('guowang', 'pl', r'^Xingwang'),
    ('rassvet',     'pl', r'^Rassvet'),
    ('glonass',     'bus', r'^Uragan'), ('glonass', 'pl', r'^Uragan'),
    ('gps',         'pl', r'^(GPS|Navstar)'), ('galileo', 'pl', r'^Galileo'), ('beidou', 'pl', r'^Beidou'),
    ('dove',        'pl', r'^(Dove|Flock)'), ('lemur', 'pl', r'^Lemur'), ('yaogan', 'pl', r'^Yaogan'),
    ('jilin',       'pl', r'^Jilin'), ('iceye', 'pl', r'^ICEYE'), ('transit', 'bus', r'^Transit 5'), ('dmsp', 'pl', r'^DMSP'),
    ('blokdm',      'nm', r'^Blok DM'), ('brizkm', 'nm', r'^Briz-KM'), ('brizm', 'nm', r'^Briz-M'), ('fregat', 'nm', r'^Fregat'),
    ('zenit2',      'nm', r'^Zenit-2'), ('kos3m', 'nm', r'^Kosmos-3M'),
    ('kosmos',      'nm', r'^Kosmos-\d'),
]
_SER_RE = [(sid, fld, re.compile(rx)) for sid, fld, rx in SERIES_RULES]


def series(name, pl, bus, typ):
    v = dict(nm=(name or '').strip(), pl=(pl or '').strip(), bus=(bus or '').strip())
    t = (typ or ' ').strip()[:1]
    for sid, fld, rx in _SER_RE:
        if rx.search(v[fld]):
            # обломки и ступени не получают описание серии спутника (кроме ступеней по имени)
            if t == 'D': return ''
            if t == 'R' and fld != 'nm': return ''
            if t == 'P' and sid in ('blokdm', 'brizkm', 'brizm', 'fregat', 'zenit2', 'kos3m'): continue
            return sid
    return ''


def mega(name, typ, pl='', owner=''):
    n, p = name.lower(), (pl or '').lower()
    # группировка — это спутники; обломки, ступени и детали (направляющие, крышки) в неё не входят
    if not typ or typ[0] != 'P': return 0
    for k, (_, _, rule) in enumerate(MEGA_DEF):
        if rule(n, p, owner or ''): return k + 1
    if len(typ) > 10 and typ[10] == 'M': return len(MEGA) - 1
    return 0
PURPOSES = ['Связь', 'Наблюдение Земли', 'Навигация', 'Метео и климат', 'Наука', 'Технологии', 'Разведка и РЭБ', 'Прочее', 'Нет данных']
def purpose(cat):
    c = (cat or '').replace('?', '').replace('*', '').split('/')[0]
    if c.startswith('COM'): return 0
    if c in ('IMG', 'IMG-R', 'EOSCI'): return 1
    if c == 'NAV': return 2
    if c in ('MET', 'MET-RO'): return 3
    if c in ('SCI', 'AST', 'PLAN', 'SS', 'GEOD', 'MGRAV'): return 4
    if c in ('TECH', 'CAL'): return 5
    if c in ('SIG', 'EW'): return 6
    return 7 if c else 8
SECTORS = ['Коммерческий', 'Гражданский гос.', 'Военный', 'Университеты и любители', 'Нет данных']
def sector(cls):
    c = (cls or '-')[:1]
    return {'B': 0, 'C': 1, 'D': 2, 'A': 3}.get(c, 4)
STATUS = ['На орбите', 'Потерян (не отслеживается)', 'Сошёл с орбиты', 'Ушёл с орбиты Земли']

GP_FIELDS = ['EPOCH', 'MEAN_MOTION', 'ECCENTRICITY', 'INCLINATION', 'RA_OF_ASC_NODE', 'ARG_OF_PERICENTER',
             'MEAN_ANOMALY', 'BSTAR', 'MEAN_MOTION_DOT', 'MEAN_MOTION_DDOT', 'NORAD_CAT_ID', 'OBJECT_ID', 'ELEMENT_SET_NO', 'REV_AT_EPOCH']

def read_gp_rows():
    """Самая свежая строка OMM на каждый NORAD из data/gp/*.csv (+ имя файла-группы).
    spacetrack.csv (полный каталог Space-Track) даёт орбиты, но группу (active, *-debris) берём из файлов CelesTrak,
    если объект есть и там: по ней определяется категория новых объектов."""
    import csv, glob
    best, grps = {}, {}
    for fn in sorted(glob.glob(os.path.join(DATA, 'gp', '*.csv'))):
        grp = os.path.splitext(os.path.basename(fn))[0]
        with open(fn, encoding='utf-8-sig', errors='replace') as f:
            for row in csv.DictReader(f):
                try: n = int(row['NORAD_CAT_ID'])
                except (KeyError, ValueError): continue
                row['_grp'] = grp
                if grp != 'spacetrack': grps.setdefault(n, grp)
                if n not in best or row['EPOCH'] > best[n]['EPOCH']: best[n] = row
    for n, row in best.items():
        row['_src'] = row['_grp']
        if n in grps: row['_grp'] = grps[n]
    return best

def epoch_yf(e):
    try:
        d = datetime.datetime.fromisoformat(e[:19])
        y0 = datetime.datetime(d.year, 1, 1); y1 = datetime.datetime(d.year + 1, 1, 1)
        return d.year + (d - y0).total_seconds() / (y1 - y0).total_seconds()
    except Exception: return None

UNIDENT = re.compile(r'^(object|obj)\b|^tba|^unknown|^\d{4}-\d{3}[a-z]*$', re.I)

def add_celestrak_only(recs, gcat_norads, gcat_pieces):
    """Объекты, которые CelesTrak уже ведёт, а в GCAT их ещё нет (свежие запуски): добавляем предварительно."""
    best = read_gp_rows()
    if not best: return 0
    have = {r['satcat'] for r in recs if r['satcat']} | gcat_norads
    by_launch = {}
    for r in recs:
        lid = (r['piece'] or '')[:8]
        if len(lid) == 8 and lid[4] == '-': by_launch.setdefault(lid, []).append(r)
    first_epoch = {}
    for n, row in best.items():
        lid = (row.get('OBJECT_ID') or '')[:8]; e = epoch_yf(row['EPOCH'])
        if e is not None and len(lid) == 8: first_epoch[lid] = min(first_epoch.get(lid, 9e9), e)
    added = 0
    for n, row in best.items():
        if n in have or (row.get('OBJECT_ID') or '').strip() in gcat_pieces: continue
        if row['_grp'] == 'spacetrack': continue   # без группы CelesTrak не знаем, работает ли объект — ждём GCAT
        try:
            mm = float(row['MEAN_MOTION']); ecc = float(row['ECCENTRICITY']); inc = float(row['INCLINATION'])
        except (KeyError, ValueError): continue
        if mm <= 0: continue
        a = (398600.4418 / (mm * 2 * math.pi / 86400) ** 2) ** (1 / 3)
        peri, apo = a * (1 - ecc) - 6378.135, a * (1 + ecc) - 6378.135
        if peri < 80: continue
        name = (row.get('OBJECT_NAME') or '').strip(); piece = (row.get('OBJECT_ID') or '').strip(); lid = piece[:8]
        sib = by_launch.get(lid, [])
        un = name.upper()
        typ = 'R' if (' R/B' in un or un.endswith('R/B')) else 'D' if (' DEB' in un or row['_grp'].endswith('-debris')) else 'P'
        launch = min((r['launch'] for r in sib), default=None)
        if launch is None: launch = first_epoch.get(lid) or epoch_yf(row['EPOCH'])
        if launch is None: continue
        state = sib[0]['state'] if sib else ''
        pretty = name
        op = ''
        recs.append(dict(launch=launch, decay=None, peri=max(peri, 100.0), apo=apo, inc=inc,
                         cat={'P': 0 if row['_grp'] in ('active', 'last-30-days') else 1, 'R': 2, 'D': 3}[typ],
                         country=country(state), orbit=orbit_class(op, peri, apo), mega=mega(name, typ),
                         purpose=8, sector=4, status=0, geolong=None, satcat=n, name=pretty, piece=piece,
                         owner='', state=state, mass='', subtype=typ, jcat='', flags='ct'))
        added += 1
    return added

def infer_groups(recs):
    """Неопознанные спутники запуска («Object A» и т.п.) получают группировку остальных спутников того же запуска."""
    from collections import defaultdict
    L = defaultdict(list)
    for r in recs:
        lid = (r['piece'] or '')[:8]
        if r['subtype'] == 'P' and len(lid) == 8 and lid[4] == '-': L[lid].append(r)
    n_set = 0
    for lid, rs in L.items():
        named = [r for r in rs if not UNIDENT.search((r['name'] or '').strip())]
        groups = {r['mega'] for r in named if 0 < r['mega'] < len(MEGA) - 1}
        if len(groups) != 1: continue
        g = groups.pop(); share = sum(1 for r in named if r['mega'] == g) / max(1, len(named))
        if share < 0.6: continue
        for r in rs:
            if r['mega'] == 0 and UNIDENT.search((r['name'] or '').strip()):
                r['mega'] = g; r['flags'] = (r.get('flags', '') + ' pg').strip(); n_set += 1
    return n_set

def write_gp(recs):
    """Свежие орбиты CelesTrak (CSV/OMM) из data/gp/*.csv -> site/data/gp.json (индекс объекта в каталоге + элементы)."""
    import csv, glob
    files = sorted(glob.glob(os.path.join(DATA, 'gp', '*.csv')))
    out = os.path.join(OUT, 'gp.json')
    if not files:
        if os.path.exists(out): os.remove(out)
        print('gp: нет data/gp/*.csv — положения условные'); return
    idx = {}
    bypiece = {}
    for i, r in enumerate(recs):
        if r['satcat']: idx[r['satcat']] = i
        elif r['piece']: bypiece[r['piece'].strip()] = i
    best = read_gp_rows()
    rows, miss, newest = [], 0, ''
    for n, row in best.items():
        i = idx.get(n)
        if i is None: i = bypiece.get((row.get('OBJECT_ID') or '').strip())
        if i is None or recs[i]['decay'] is not None: miss += 1; continue
        try:
            vals = [row['EPOCH']] + [float(row[k]) for k in GP_FIELDS[1:10]] + [n, row.get('OBJECT_ID', ''),
                    int(float(row.get('ELEMENT_SET_NO') or 999)), int(float(row.get('REV_AT_EPOCH') or 0))]
        except (KeyError, ValueError): miss += 1; continue
        rows.append([i] + vals); newest = max(newest, row['EPOCH'])
    rows.sort()
    st = sum(1 for r in best.values() if r.get('_src') == 'spacetrack')
    json.dump({'src': 'CelesTrak GP (OMM CSV)' + (f' + Space-Track GP ({st})' if st else ''), 'newest': newest, 'f': ['idx'] + GP_FIELDS, 'd': rows},
              open(out, 'w'), separators=(',', ':'))
    print('gp: файлов %d, объектов с орбитой %d, не найдено в каталоге/сошли %d, самая свежая эпоха %s, %d байт'
          % (len(files), len(rows), miss, newest, os.path.getsize(out)))

def main():
    sat, upd = load(os.path.join(DATA, 'satcat.tsv'))
    cur = {}
    if os.path.exists(os.path.join(DATA, 'currentcat.tsv')):
        rows, upd2 = load(os.path.join(DATA, 'currentcat.tsv'))
        cur = {r['JCAT']: r for r in rows}
        upd = upd2 or upd
    act = {}
    if os.path.exists(os.path.join(DATA, 'active.tsv')):
        rows, _ = load(os.path.join(DATA, 'active.tsv'))
        act = {r['JCAT']: r for r in rows}

    # satcat.tsv в GCAT обновляется реже: объекты, которые уже есть в currentcat, но ещё не в satcat,
    # добавляем из currentcat (поля называются так же; массы и PLName там нет)
    known = {s['JCAT'] for s in sat}
    extra = 0
    for j, c in cur.items():
        if j in known or not j.startswith('S'): continue
        sat.append({'JCAT': j, 'Satcat': c.get('Satcat', ''), 'Name': c.get('Name', ''), 'Piece': c.get('Piece', ''),
                    'Type': c.get('Type', '') or c.get('Active', 'Z'), 'LDate': c.get('LDate', ''), 'SDate': c.get('SDate', ''), 'DDate': c.get('DDate', '-'),
                    'Status': '', 'Owner': c.get('Owner', ''), 'State': c.get('State', ''), 'Mass': '',
                    'Perigee': c.get('Perigee', ''), 'Apogee': c.get('Apogee', ''), 'Inc': c.get('Inc', ''), 'OpOrbit': c.get('OpOrbit', '')})
        extra += 1
    print('added from currentcat (not yet in satcat):', extra)
    recs = []
    for s in sat:
        j = s['JCAT']; c = cur.get(j, {})
        typ = s['Type'] or ' '
        if typ[0] not in 'PRCDZ': continue
        launch = yearfrac(s['LDate'])
        if launch is None: continue
        # обломки появляются в момент разрушения (SDate), а не в день запуска родителя
        if typ[0] == 'D':
            sd = yearfrac(s.get('SDate', '') or '')
            if sd is not None and sd > launch: launch = sd
        es = c.get('ExpandedStatus', '')
        dd = c.get('DDate', s['DDate']) if c else s['DDate']
        decay = yearfrac(dd)
        status = 0
        if es.startswith('Lost') or s['Status'] == 'OX': status = 1
        if decay is not None: status = 2
        if es.startswith('In solar orbit') or s['Status'] in ('DSO', 'DSA'):
            status = 3
            if decay is None: decay = launch
        if es.startswith('Attached'):
            # части станций и связки — показываем родителя, а не каждую деталь
            if decay is None: continue
        if decay is not None and decay < launch: decay = launch
        # орбита: текущая для объектов на орбите, иначе на дату ODate из satcat
        peri = num(c.get('Perigee', '')) if c else None
        apo = num(c.get('Apogee', '')) if c else None
        inc = num(c.get('Inc', '')) if c else None
        op = c.get('OpOrbit', '') if c else ''
        if peri is None or apo is None or inc is None:
            peri, apo, inc, op = num(s['Perigee']), num(s['Apogee']), num(s['Inc']), s['OpOrbit']
        if peri is None or apo is None or inc is None: continue
        if apo > 2_000_000 or peri < 80 and apo < 80: continue
        peri = max(peri, 100.0)
        code = (c.get('Active') if c else '') or {'P': 'P', 'R': 'R', 'C': 'C', 'D': 'D', 'Z': 'Z'}[typ[0]]
        cat = CAT_OF.get(code, 4)
        a = act.get(j)
        if s['Satcat'] in ('25544', '20580', '48274') and status == 0: cat = 0  # МКС, Hubble, Тяньгун работают
        name = s['Name']
        if s['Satcat'] == '25544': name = 'ISS (Zarya)'
        geolong = None
        if a and a.get('GeoLong', '-') not in ('-', ''):
            g = a['GeoLong'].strip()
            v = num(g.rstrip('EW'))
            if v is not None: geolong = -v if g.endswith('W') else v
            # долгота «точки стояния» имеет смысл только для околостационарной орбиты (у MEV-1, Шицзянь-25 и т. п. она не такая)
            if not (peri > 34000 and apo < 37600): geolong = None
        recs.append(dict(
            launch=launch, decay=decay, peri=peri, apo=apo, inc=inc,
            cat=cat, country=country(s['State']), orbit=orbit_class(op, peri, apo),
            mega=mega(s['Name'], typ, s.get('PLName', ''), s.get('Owner', '')), purpose=purpose(a['Category']) if a else 8,
            sector=sector(a['Class']) if a else 4, status=status,
            geolong=geolong, satcat=int(s['Satcat']) if s['Satcat'].isdigit() else 0,
            name=name, piece=s['Piece'], owner=s['Owner'], state=s['State'], mass=s['Mass'],
            size=max([v for v in (num(s.get('Length', '')), num(s.get('Diameter', '')), num(s.get('Span', ''))) if v] or [0]),
            subtype=typ[0], jcat=j, ser=series(s['Name'], s.get('PLName', ''), s.get('Bus', ''), typ)))
    ct = add_celestrak_only(recs, {int(x['Satcat']) for x in sat if x['Satcat'].isdigit()}, {x['Piece'].strip() for x in sat})
    pg = infer_groups(recs)
    # страна для новых объектов без «соседей» в GCAT — по их группировке (например, «Рассвет» → Россия)
    from collections import Counter as _C
    gstate = {}
    for r in recs:
        if r['mega'] and r['state'] and not r.get('flags'): gstate.setdefault(r['mega'], _C())[r['state']] += 1
    for r in recs:
        if 'ct' in r.get('flags', '') and not r['state'] and r['mega'] in gstate:
            r['state'] = gstate[r['mega']].most_common(1)[0][0]; r['country'] = country(r['state'])
    print('celestrak-only (ещё нет в GCAT): %d; группировка по запуску (предварительно): %d' % (ct, pg))
    recs.sort(key=lambda r: r['launch'])
    N = len(recs)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'objects.bin'), 'wb') as f:
        f.write(b'DBR1'); f.write(struct.pack('<I', N))
        for k in ('launch', 'decay', 'peri', 'apo', 'inc', 'geolong'):
            f.write(struct.pack('<%df' % N, *[(r[k] if r[k] is not None else (-9999.0 if k == 'geolong' else 9999.0)) for r in recs]))
        f.write(struct.pack('<%dI' % N, *[r['satcat'] for r in recs]))
        for k in ('cat', 'country', 'orbit', 'mega', 'purpose', 'sector', 'status'):
            f.write(bytes(r[k] for r in recs))
        f.write(bytes(ord(r['subtype']) for r in recs))
    write_gp(recs)
    clean = lambda x: (x or '').replace('\t', ' ').replace('\n', ' ')
    with open(os.path.join(OUT, 'names.tsv'), 'w', encoding='utf-8') as f:
        for r in recs:
            m = num(r['mass'])
            f.write('\t'.join([clean(r['name']), clean(r['piece']), clean(r['owner']), clean(r['state']),
                               '' if m is None else ('%g' % m), r.get('flags', ''),
                               ('%g' % round(r['size'], 1)) if r.get('size') else '', r.get('ser', '')]) + '\n')
    meta = dict(updated=upd, source="J. McDowell's GCAT (planet4589.org/space/gcat), CC-BY",
                count=N, inOrbit=sum(1 for r in recs if r['decay'] is None),
                cats=CATS, countries=COUNTRIES, orbits=ORBITS, mega=MEGA, megaSections=MEGA_SECTIONS, purposes=PURPOSES,
                sectors=SECTORS, status=STATUS,
                layout='magic DBR1, u32 N, f32 launch,decay(9999=на орбите),peri,apo,inc,geolong(-9999=нет); u32 satcat; u8 cat,country,orbit(bit4=полярная/ССО),mega,purpose,sector,status,subtype')
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), ensure_ascii=False, indent=1)
    from collections import Counter
    now = [r for r in recs if r['decay'] is None]
    print('objects', N, 'in orbit', len(now))
    print('in orbit by cat', {CATS[k]: v for k, v in sorted(Counter(r['cat'] for r in now).items())})
    print('by country', {COUNTRIES[k]: v for k, v in sorted(Counter(r['country'] for r in now).items())})
    allc = Counter(r['mega'] for r in recs)
    print('groups (на орбите / всего):')
    for k, v in sorted(Counter(r['mega'] for r in now).items()): print('   %-20s %6d / %6d' % (MEGA[k], v, allc[k]))
    print('purpose', {PURPOSES[k]: v for k, v in sorted(Counter(r['purpose'] for r in now).items())})
    print('orbit', {ORBITS[k & 15]: v for k, v in sorted(Counter(r['orbit'] & 15 for r in now).items())}, 'polar', sum(1 for r in now if r['orbit'] & 16))
    print('geolong', sum(1 for r in recs if r['geolong'] is not None))

if __name__ == '__main__':
    main()
