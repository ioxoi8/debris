#!/usr/bin/env python3
"""Debris Globe — статические страницы для поисковиков (русский язык).

  python tools/build_pages.py            # site/sat/<NORAD>.html, site/g/<серия>.html, site/catalog.html, site/sitemap.xml

Берёт то, что уже собрано: site/data/objects.bin + names.tsv (tools/prepare_gcat.py), meta.json и src/series.json
(описания серий и известных объектов — те же, что в карточке на глобусе). Адрес сайта в страницах — заглушка __BASE__,
её заменяет deploy/site_meta.py при публикации (на GitHub Pages — автоматически).

Страницы объектов — для спутников на орбите, кроме мегагруппировок (Starlink, OneWeb, Kuiper и т. п.: для них есть страница
группировки), и для известных объектов из series.json. На каждой: сведения, описание серии и кнопка «Показать на 3D-глобусе».
"""
import datetime, html, json, os, re, struct, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
DATA = os.path.join(SITE, 'data')

# мегагруппировки: отдельных страниц на каждый спутник не делаем (тысячи почти одинаковых)
MEGA_SKIP = {'Starlink', 'OneWeb', 'Kuiper', 'Qianfan', 'Guowang', 'Planet', 'Spire', 'Geely', 'Tianqi', 'Kinéis'}
SER_SKIP = {'starlink', 'starshield', 'oneweb', 'kuiper', 'qianfan', 'guowang', 'dove', 'lemur'}
CAT_RU = ['Работающий спутник', 'Неработающий спутник', 'Ступень ракеты', 'Обломок', 'Неизвестный объект']
STATUS_RU = ['На орбите', 'Потерян: не отслеживается', 'Сошёл с орбиты', 'Покинул орбиту Земли']
RU_PREF = {'Kosmos': 'Космос', 'Molniya': 'Молния', 'Meteor': 'Метеор', 'Gonets': 'Гонец', 'Ekspress': 'Экспресс', 'Resurs': 'Ресурс',
           'Elektro': 'Электро', 'Luch': 'Луч', 'Yamal': 'Ямал', 'Raduga': 'Радуга', 'Gorizont': 'Горизонт', 'Ekran': 'Экран',
           'Okean': 'Океан', 'Kondor': 'Кондор', 'Obzor': 'Обзор', 'Bars': 'Барс', 'Persona': 'Персона', 'Lotos': 'Лотос',
           'Tundra': 'Тундра', 'Meridian': 'Меридиан', 'Rodnik': 'Родник', 'Strela': 'Стрела', 'Parus': 'Парус', 'Tsikada': 'Цикада',
           'Nadezhda': 'Надежда', 'Kanopus': 'Канопус', 'Arktika': 'Арктика', 'Glonass': 'ГЛОНАСС', 'Uragan': 'Ураган',
           'Interkosmos': 'Интеркосмос', 'Zond': 'Зонд', 'Mir': 'Мир', 'Salyut': 'Салют', 'Zarya': 'Заря', 'Spektr': 'Спектр',
           'Aist': 'Аист', 'Zenit': 'Зенит', 'Blagovest': 'Благовест', 'Sfera': 'Сфера', 'Taifun': 'Тайфун', 'Musson': 'Муссон'}
E = html.escape


def load():
    meta = json.load(open(os.path.join(DATA, 'meta.json'), encoding='utf-8'))
    b = open(os.path.join(DATA, 'objects.bin'), 'rb').read()
    if b[:4] != b'DBR1': raise SystemExit('objects.bin: не тот формат')
    n = struct.unpack_from('<I', b, 4)[0]
    off = 8
    f32 = {}
    for k in ('launch', 'decay', 'peri', 'apo', 'inc', 'geolong'):
        f32[k] = struct.unpack_from(f'<{n}f', b, off); off += 4 * n
    sat = struct.unpack_from(f'<{n}I', b, off); off += 4 * n
    u8 = {}
    for k in ('cat', 'country', 'orbit', 'mega', 'purpose', 'sector', 'status', 'subtype'):
        u8[k] = b[off:off + n]; off += n
    names = [l.rstrip('\n').split('\t') for l in open(os.path.join(DATA, 'names.tsv'), encoding='utf-8')]
    if len(names) < n: raise SystemExit('names.tsv короче objects.bin')
    ser = json.load(open(os.path.join(ROOT, 'src', 'series.json'), encoding='utf-8'))
    states = json.load(open(os.path.join(ROOT, 'tools', 'states_ru.json'), encoding='utf-8'))
    objs = []
    for i in range(n):
        f = names[i] + [''] * 8
        objs.append(dict(i=i, norad=sat[i], name=f[0] or '—', cospar=f[1], owner=f[2], state=f[3], mass=f[4], size=f[6], ser=f[7],
                         launch=f32['launch'][i], decay=f32['decay'][i], peri=f32['peri'][i], apo=f32['apo'][i], inc=f32['inc'][i],
                         cat=u8['cat'][i], mega=u8['mega'][i], purpose=u8['purpose'][i], status=u8['status'][i]))
    return meta, objs, ser, states


def ydate(y):
    """дробный год -> «4 октября 1957»"""
    if not y or y > 3000: return '—'
    yi = int(y); t0 = datetime.datetime(yi, 1, 1); t1 = datetime.datetime(yi + 1, 1, 1)
    d = t0 + (t1 - t0) * (y - yi)
    mon = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
    return f'{d.day} {mon[d.month - 1]} {d.year}'


def ru_name(nm):
    m = re.match(r'([A-Za-z]+)([\s\-].*)?$', nm)
    if m and m.group(1) in RU_PREF: return RU_PREF[m.group(1)] + (m.group(2) or '')
    return ''


def period_min(peri, apo):
    a = 6378.137 + (peri + apo) / 2
    return 2 * 3.141592653589793 * (a ** 3 / 398600.4418) ** .5 / 60


def fmt(x):
    return f'{x:,.0f}'.replace(',', ' ')


CSS = """:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#05080f;color:#e8edf5;font:16px/1.55 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
a{color:#7fd6ff}header,main,footer{max-width:820px;margin:0 auto;padding:0 20px}header{display:flex;gap:14px;align-items:center;padding-top:18px;font-size:14px}
header a.logo{font-weight:600;color:#fff;text-decoration:none}nav.bc{color:#8792a3;font-size:14px;margin:18px 0 0}h1{font-size:30px;line-height:1.15;margin:6px 0 4px;font-weight:600}
.sub{color:#8792a3;font-size:14px}.cta{display:inline-block;margin:18px 0 6px;padding:12px 20px;border-radius:12px;background:#1d6fa5;color:#fff;text-decoration:none;font-weight:600}
.cta:hover{background:#2582c0}.desc{background:#0c1322;border:1px solid #1b2537;border-radius:14px;padding:14px 18px;margin:16px 0}.desc b{display:block;margin-bottom:4px}
dl{display:grid;grid-template-columns:minmax(140px,max-content) 1fr;gap:6px 18px;margin:18px 0}dt{color:#8792a3}dd{margin:0}
table{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}td,th{padding:6px 8px;border-bottom:1px solid #1b2537;text-align:left}th{color:#8792a3;font-weight:500}
td.n{text-align:right;font-variant-numeric:tabular-nums}ul.cols{columns:2;padding-left:18px}footer{color:#6b7587;font-size:13px;padding:30px 20px 40px}
@media(max-width:560px){h1{font-size:24px}ul.cols{columns:1}}"""


def page(title, desc, canon, body, crumbs=''):
    """Ссылки внутри страницы — относительные (работают на любом адресе); полный адрес __BASE__ — только в canonical и og."""
    s = _page(title, desc, canon, body, crumbs)
    rel = '../' if '/' in canon else './'
    s = s.replace('__REL__', rel)
    head, sep, rest = s.partition('</head>')
    return head + sep + rest.replace('href="__BASE__/', f'href="{rel}')


def _page(title, desc, canon, body, crumbs=''):
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}">
<link rel="canonical" href="__BASE__/{canon}"><meta property="og:type" content="website"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}"><meta property="og:image" content="__BASE__/preview.jpg"><meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="__REL__pages.css"></head><body>
<header><a class="logo" href="__BASE__/">Debris Globe</a><a href="__BASE__/catalog.html">Каталог</a></header>
<main>{crumbs}{body}</main>
<footer>Данные: каталог GCAT Джонатана Макдауэлла (planet4589.org, CC-BY), орбиты CelesTrak. Обновляется ежедневно.
Положение в реальном времени — на <a href="__BASE__/">3D-глобусе Debris Globe</a>.</footer></body></html>"""


def obj_facts(o, states):
    rows = [('Тип', CAT_RU[o['cat']] if o['cat'] < 5 else '—'),
            ('Страна', states.get(o['state'], o['state'] or '—')),
            ('Оператор', o['owner'] or '—'),
            ('Запуск', ydate(o['launch'])),
            ('Статус', STATUS_RU[o['status']] if o['status'] < 4 else '—')]
    if o['status'] == 0 and o['peri'] > 0:
        rows += [('Перигей', fmt(o['peri']) + ' км'), ('Апогей', fmt(o['apo']) + ' км'), ('Наклонение', f"{o['inc']:.1f}°".replace('.', ',')),
                 ('Период обращения', (f"{period_min(o['peri'], o['apo']):.1f} мин" if period_min(o['peri'], o['apo']) < 300 else f"{period_min(o['peri'], o['apo']) / 60:.1f} ч").replace('.', ','))]
    if o['norad'] in (25544, 48274): return '<dl>' + ''.join(f'<dt>{E(a)}</dt><dd>{E(b)}</dd>' for a, b in rows) + '</dl>'  # в GCAT масса и размер — только первого модуля станции
    try:
        m = float(o['mass'])
        if m > 0: rows.append(('Масса', fmt(m) + ' кг'))
    except ValueError: pass
    try:
        z = float(o['size'])
        if z > 0: rows.append(('Наибольший размер', (f'{z:g} м').replace('.', ',')))
    except ValueError: pass
    return '<dl>' + ''.join(f'<dt>{E(a)}</dt><dd>{E(b)}</dd>' for a, b in rows) + '</dl>'


def main():
    meta, objs, SD, states = load()
    ser, od = SD['ser'], SD['obj']
    mega = meta['mega']
    inorb = [o for o in objs if o['status'] == 0]
    by_ser = {}
    for o in objs:
        if o['ser']: by_ser.setdefault(o['ser'], []).append(o)
    sel = []
    for o in inorb:
        if str(o['norad']) in od: sel.append(o); continue
        if o['cat'] > 1 or not o['norad']: continue
        if mega[o['mega']] in MEGA_SKIP or o['ser'] in SER_SKIP: continue
        sel.append(o)
    have = {o['norad'] for o in sel}
    wiki = {}   # описания из Википедии (tools/prepare_wiki.py), если есть
    wdir = os.path.join(DATA, 'wiki')
    if os.path.isdir(wdir):
        for fn in os.listdir(wdir):
            if fn != 'index.json' and fn.endswith('.json'): wiki.update(json.load(open(os.path.join(wdir, fn), encoding='utf-8')))
    for d in ('sat', 'g'):
        os.makedirs(os.path.join(SITE, d), exist_ok=True)
        for fn in os.listdir(os.path.join(SITE, d)):
            if fn.endswith('.html'): os.remove(os.path.join(SITE, d, fn))
    urls = ['', 'catalog.html']
    open(os.path.join(SITE, 'pages.css'), 'w', encoding='utf-8').write(CSS + '\n')
    # объекты
    for o in sel:
        nm, rn = o['name'], ru_name(o['name'])
        sd = ser.get(o['ser']) if o['ser'] else None
        title = f"{rn or nm}{f' ({nm})' if rn else ''} — где сейчас на орбите, высота и сведения | Debris Globe"
        what = CAT_RU[o['cat']].lower()
        desc = (f"{rn or nm}: {what}, {states.get(o['state'], o['state'])}, запуск {ydate(o['launch'])}."
                + (f" Перигей {fmt(o['peri'])} км, апогей {fmt(o['apo'])} км." if o['peri'] > 0 else '') + ' Где он сейчас — на 3D-глобусе.')
        body = [f'<h1>{E(rn or nm)}</h1><div class="sub">{E(nm) + " · " if rn else ""}NORAD {o["norad"]} · {E(o["cospar"])}</div>',
                f'<a class="cta" href="__BASE__/#sel={o["norad"]}&amp;fol=1">Показать на 3D-глобусе, где он сейчас</a>']
        if str(o['norad']) in od: body.append(f'<div class="desc">{E(od[str(o["norad"])][0])}</div>')
        elif str(o['norad']) in wiki and 'ru' in wiki[str(o['norad'])]:
            wt, wtitle = wiki[str(o['norad'])]['ru']
            wurl = 'https://ru.wikipedia.org/wiki/' + urllib.parse.quote(wtitle.replace(' ', '_'))
            body.append(f'<div class="desc">{E(wt)} <span class="sub">— <a href="{wurl}" rel="noopener">Википедия</a>, '
                        f'<a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="license noopener">CC BY-SA 4.0</a></span></div>')
        if sd: body.append(f'<div class="desc"><b>{E(sd["t"])}</b>{E(sd["x"])} <a href="__BASE__/g/{o["ser"]}.html">Все спутники серии →</a></div>')
        body.append(obj_facts(o, states))
        if sd:
            mates = [m for m in by_ser[o['ser']] if m['norad'] in have and m['norad'] != o['norad']][:24]
            if mates:
                body.append('<h2 style="font-size:19px;font-weight:600">Другие спутники серии на орбите</h2><ul class="cols">'
                            + ''.join(f'<li><a href="__BASE__/sat/{m["norad"]}.html">{E(ru_name(m["name"]) or m["name"])}</a></li>' for m in mates) + '</ul>')
        sl = f' → <a href="__BASE__/g/{o["ser"]}.html">{E(sd["t"])}</a>' if sd else ''
        crumbs = f'<nav class="bc"><a href="__BASE__/catalog.html">Каталог</a>{sl}</nav>'
        open(os.path.join(SITE, 'sat', f"{o['norad']}.html"), 'w', encoding='utf-8').write(page(title, desc, f"sat/{o['norad']}.html", ''.join(body), crumbs))
        urls.append(f"sat/{o['norad']}.html")
    # серии
    rows_cat = []
    for sid, sd in ser.items():
        mem = by_ser.get(sid, [])
        if not mem: continue
        live = sorted([m for m in mem if m['status'] == 0], key=lambda m: m['launch'])
        first = min(m['launch'] for m in mem)
        title = f"{sd['t']} — все спутники на орбите сейчас | Debris Globe"
        desc = f"{sd['t']}: {sd['x'][:150].rsplit(' ', 1)[0]}… На орбите сейчас: {len(live)}."
        cta = f'<a class="cta" href="__BASE__/#sel={live[0]["norad"]}&amp;fol=1">Показать на 3D-глобусе</a>' if live and live[0]['norad'] else ''
        def row(m):
            nm = E(ru_name(m['name']) or m['name'])
            if m['norad'] in have: nm = f'<a href="__BASE__/sat/{m["norad"]}.html">{nm}</a>'
            yr = int(m['launch']) if m['launch'] < 3000 else '—'
            pe = fmt(m['peri']) if m['peri'] > 0 else '—'
            ap = fmt(m['apo']) if m['apo'] > 0 else '—'
            return (f'<tr><td>{nm}</td><td class="n">{m["norad"] or "—"}</td><td class="n">{yr}</td>'
                    f'<td class="n">{pe}</td><td class="n">{ap}</td><td>{E(CAT_RU[m["cat"]])}</td></tr>')
        tab = ''.join(row(m) for m in live[:600])
        body = (f'<h1>{E(sd["t"])}</h1><div class="sub">Запущено всего: {len(mem)} · на орбите сейчас: {len(live)} · первый запуск: {int(first)}</div>{cta}'
                f'<div class="desc">{E(sd["x"])}</div>'
                + (f'<h2 style="font-size:19px;font-weight:600">На орбите сейчас</h2><table><tr><th>Название</th><th>NORAD</th><th>Год</th><th>Перигей, км</th><th>Апогей, км</th><th>Тип</th></tr>{tab}</table>'
                   + (f'<p class="sub">Показаны первые 600 из {len(live)}.</p>' if len(live) > 600 else '') if live else '<p>Сейчас на орбите таких объектов нет.</p>'))
        crumbs = '<nav class="bc"><a href="__BASE__/catalog.html">Каталог</a></nav>'
        open(os.path.join(SITE, 'g', f'{sid}.html'), 'w', encoding='utf-8').write(page(title, desc, f'g/{sid}.html', body, crumbs))
        urls.append(f'g/{sid}.html')
        rows_cat.append((sd['t'], sid, len(live), len(mem)))
    # каталог
    rows_cat.sort(key=lambda r: -r[2])
    famous = ''.join(f'<li><a href="__BASE__/sat/{k}.html">{E(next((ru_name(o["name"]) or o["name"]) for o in sel if str(o["norad"]) == k))}</a></li>'
                     for k in od if int(k) in have)
    body = ('<h1>Каталог объектов на орбите</h1><div class="sub">Серии и группировки спутников, ступени и известные объекты. '
            f'Всего на орбите: {fmt(len(inorb))} объектов, страниц спутников: {fmt(len(sel))}.</div>'
            '<a class="cta" href="__BASE__/">Открыть 3D-глобус</a> &nbsp; <a href="__BASE__/iss/index.html">Когда увидеть МКС над вашим городом →</a>'
            f'<h2 style="font-size:19px;font-weight:600">Известные объекты</h2><ul class="cols">{famous}</ul>'
            '<h2 style="font-size:19px;font-weight:600">Серии и группировки</h2><table><tr><th>Серия</th><th>На орбите</th><th>Запущено</th></tr>'
            + ''.join(f'<tr><td><a href="__BASE__/g/{sid}.html">{E(t)}</a></td><td class="n">{fmt(a)}</td><td class="n">{fmt(b)}</td></tr>' for t, sid, a, b in rows_cat)
            + '</table>')
    open(os.path.join(SITE, 'catalog.html'), 'w', encoding='utf-8').write(
        page('Каталог спутников и космического мусора на орбите | Debris Globe',
             'Каталог объектов на орбите Земли: серии и группировки спутников, ступени ракет, известные станции и телескопы. Данные обновляются ежедневно.',
             'catalog.html', body))
    iss = os.path.join(SITE, 'iss')   # страницы «Когда увидеть МКС» (tools/build_passes.py)
    if os.path.isdir(iss):
        urls += sorted(f'iss/{fn}' for fn in os.listdir(iss) if fn.endswith('.html'))
    today = datetime.date.today().isoformat()
    sm = ''.join(f'<url><loc>__BASE__/{u}</loc><lastmod>{today}</lastmod></url>' for u in urls)
    open(os.path.join(SITE, 'sitemap.xml'), 'w', encoding='utf-8').write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    print(f'страниц: объектов {len(sel)}, серий {len(rows_cat)}, всего в sitemap {len(urls)}')


if __name__ == '__main__':
    main()
