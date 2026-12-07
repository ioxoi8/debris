#!/usr/bin/env python3
"""Debris Globe — страницы «Когда увидеть МКС» для городов (видимые пролёты на 10 суток вперёд).

  python tools/build_passes.py        # site/iss/<город>.html и site/iss/index.html

Орбита МКС — из data/gp/active.csv (CelesTrak, обновляется вместе с данными); расчёт SGP4 (pip install numpy sgp4).
Пролёт «видимый»: МКС выше 10°, освещена Солнцем, а у наблюдателя Солнце ниже −6° (сумерки или ночь).
Время — местное (часовой пояс города без перехода на летнее время). Страницы пересобираются каждый день.
"""
import csv, datetime, html, math, os
import numpy as np
from sgp4.api import Satrec, SatrecArray, WGS72, jday

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'iss')
DAYS, STEP = 10, 10.0  # суток вперёд, шаг в секундах
E = html.escape
RE = 6378.137

# город, slug, широта, долгота, UTC±ч, родительный падеж («над Москвой»)
CITIES = [
    ('Москва', 'moskva', 55.7558, 37.6173, 3, 'Москвой'), ('Санкт-Петербург', 'sankt-peterburg', 59.9343, 30.3351, 3, 'Санкт-Петербургом'),
    ('Новосибирск', 'novosibirsk', 55.0084, 82.9357, 7, 'Новосибирском'), ('Екатеринбург', 'ekaterinburg', 56.8389, 60.6057, 5, 'Екатеринбургом'),
    ('Казань', 'kazan', 55.7961, 49.1064, 3, 'Казанью'), ('Нижний Новгород', 'nizhniy-novgorod', 56.2965, 43.9361, 3, 'Нижним Новгородом'),
    ('Красноярск', 'krasnoyarsk', 56.0153, 92.8932, 7, 'Красноярском'), ('Челябинск', 'chelyabinsk', 55.1644, 61.4368, 5, 'Челябинском'),
    ('Самара', 'samara', 53.1959, 50.1002, 4, 'Самарой'), ('Уфа', 'ufa', 54.7388, 55.9721, 5, 'Уфой'),
    ('Ростов-на-Дону', 'rostov-na-donu', 47.2357, 39.7015, 3, 'Ростовом-на-Дону'), ('Краснодар', 'krasnodar', 45.0355, 38.9753, 3, 'Краснодаром'),
    ('Омск', 'omsk', 54.9885, 73.3242, 6, 'Омском'), ('Воронеж', 'voronezh', 51.6720, 39.1843, 3, 'Воронежем'),
    ('Пермь', 'perm', 58.0105, 56.2502, 5, 'Пермью'), ('Волгоград', 'volgograd', 48.7080, 44.5133, 3, 'Волгоградом'),
    ('Саратов', 'saratov', 51.5336, 46.0343, 4, 'Саратовом'), ('Тюмень', 'tyumen', 57.1522, 65.5272, 5, 'Тюменью'),
    ('Тольятти', 'tolyatti', 53.5078, 49.4204, 4, 'Тольятти'), ('Ижевск', 'izhevsk', 56.8526, 53.2045, 4, 'Ижевском'),
    ('Барнаул', 'barnaul', 53.3548, 83.7698, 7, 'Барнаулом'), ('Ульяновск', 'ulyanovsk', 54.3142, 48.4031, 4, 'Ульяновском'),
    ('Иркутск', 'irkutsk', 52.2870, 104.3050, 8, 'Иркутском'), ('Хабаровск', 'habarovsk', 48.4802, 135.0719, 10, 'Хабаровском'),
    ('Владивосток', 'vladivostok', 43.1155, 131.8855, 10, 'Владивостоком'), ('Ярославль', 'yaroslavl', 57.6261, 39.8845, 3, 'Ярославлем'),
    ('Махачкала', 'mahachkala', 42.9849, 47.5047, 3, 'Махачкалой'), ('Томск', 'tomsk', 56.4846, 84.9476, 7, 'Томском'),
    ('Оренбург', 'orenburg', 51.7682, 55.0969, 5, 'Оренбургом'), ('Кемерово', 'kemerovo', 55.3547, 86.0873, 7, 'Кемерово'),
    ('Новокузнецк', 'novokuznetsk', 53.7596, 87.1216, 7, 'Новокузнецком'), ('Рязань', 'ryazan', 54.6292, 39.7364, 3, 'Рязанью'),
    ('Астрахань', 'astrahan', 46.3497, 48.0408, 4, 'Астраханью'), ('Пенза', 'penza', 53.1959, 45.0183, 3, 'Пензой'),
    ('Киров', 'kirov', 58.6036, 49.6680, 3, 'Кировом'), ('Липецк', 'lipetsk', 52.6031, 39.5708, 3, 'Липецком'),
    ('Калининград', 'kaliningrad', 54.7104, 20.4522, 2, 'Калининградом'), ('Тула', 'tula', 54.1931, 37.6173, 3, 'Тулой'),
    ('Сочи', 'sochi', 43.5855, 39.7231, 3, 'Сочи'), ('Мурманск', 'murmansk', 68.9585, 33.0827, 3, 'Мурманском'),
    ('Архангельск', 'arhangelsk', 64.5399, 40.5152, 3, 'Архангельском'), ('Якутск', 'yakutsk', 62.0355, 129.6755, 9, 'Якутском'),
    ('Петропавловск-Камчатский', 'petropavlovsk-kamchatskiy', 53.0452, 158.6483, 12, 'Петропавловском-Камчатским'),
    ('Магадан', 'magadan', 59.5682, 150.8085, 11, 'Магаданом'), ('Южно-Сахалинск', 'yuzhno-sahalinsk', 46.9591, 142.7380, 11, 'Южно-Сахалинском'),
    ('Чита', 'chita', 52.0340, 113.4994, 9, 'Читой'), ('Улан-Удэ', 'ulan-ude', 51.8335, 107.5841, 8, 'Улан-Удэ'),
    ('Сургут', 'surgut', 61.2540, 73.3962, 5, 'Сургутом'), ('Минск', 'minsk', 53.9006, 27.5590, 3, 'Минском'),
    ('Алматы', 'almaty', 43.2220, 76.8512, 5, 'Алматы'), ('Астана', 'astana', 51.1694, 71.4491, 5, 'Астаной'),
    ('Ташкент', 'tashkent', 41.2995, 69.2401, 5, 'Ташкентом'), ('Бишкек', 'bishkek', 42.8746, 74.5698, 6, 'Бишкеком'),
    ('Ереван', 'erevan', 40.1792, 44.4991, 4, 'Ереваном'), ('Баку', 'baku', 40.4093, 49.8671, 4, 'Баку'),
]
RUMB = ['С', 'ССВ', 'СВ', 'ВСВ', 'В', 'ВЮВ', 'ЮВ', 'ЮЮВ', 'Ю', 'ЮЮЗ', 'ЮЗ', 'ЗЮЗ', 'З', 'ЗСЗ', 'СЗ', 'ССЗ']
WD = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
MON = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()


def iss_satrec():
    with open(os.path.join(ROOT, 'data', 'gp', 'active.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['NORAD_CAT_ID'].strip() == '25544':
                ep = datetime.datetime.fromisoformat(r['EPOCH'])
                jd, fr = jday(ep.year, ep.month, ep.day, ep.hour, ep.minute, ep.second + ep.microsecond / 1e6)
                s = Satrec(); tw = 2 * math.pi; g = lambda k: float(r[k])
                s.sgp4init(WGS72, 'i', 25544, (jd + fr) - 2433281.5, g('BSTAR'), g('MEAN_MOTION_DOT') * tw / 1440 ** 2,
                           g('MEAN_MOTION_DDOT') * tw / 1440 ** 3, g('ECCENTRICITY'), math.radians(g('ARG_OF_PERICENTER')),
                           math.radians(g('INCLINATION')), math.radians(g('MEAN_ANOMALY')), g('MEAN_MOTION') * tw / 1440,
                           math.radians(g('RA_OF_ASC_NODE')))
                return s, ep
    raise SystemExit('в data/gp/active.csv нет МКС (25544)')


def gmst(jd):
    t = (jd - 2451545.0) / 36525
    return np.radians((280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * t * t) % 360)


def sun_dir(jd):
    n = jd - 2451545.0
    L = np.radians(280.46 + 0.9856474 * n); g = np.radians(357.528 + 0.9856003 * n)
    lam = L + np.radians(1.915 * np.sin(g) + 0.02 * np.sin(2 * g)); e = np.radians(23.439 - 4e-7 * n)
    return np.stack([np.cos(lam), np.cos(e) * np.sin(lam), np.sin(e) * np.sin(lam)], -1)


def main():
    sat, ep = iss_satrec()
    t0 = datetime.datetime.now(datetime.timezone.utc).replace(second=0, microsecond=0)
    ts = t0.timestamp() + np.arange(0, DAYS * 86400, STEP)
    jd = np.floor(ts / 86400) + 2440587.5; fr = ts / 86400 - np.floor(ts / 86400)
    err, r, _ = SatrecArray([sat]).sgp4(jd, fr)
    r = r[0]; ok = err[0] == 0
    jdf = jd + fr; th = gmst(jdf); sun = sun_dir(jdf)
    # освещена ли МКС: вне цилиндрической тени Земли
    s = (r * sun).sum(1)
    lit = ~((s < 0) & (np.linalg.norm(r - s[:, None] * sun, axis=1) < RE))
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.html'): os.remove(os.path.join(OUT, fn))
    from build_pages import page  # тот же шаблон, что у страниц объектов
    stamp = t0 + datetime.timedelta(hours=3)
    age = (t0.replace(tzinfo=None) - ep).total_seconds() / 86400
    index_rows = []
    for name, slug, lat, lon, tz, gen in CITIES:
        la, lo = math.radians(lat), math.radians(lon) + th
        up = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.full_like(lo, math.sin(la))], -1)
        obs = up * (RE + 0.15)
        d = r - obs; dist = np.linalg.norm(d, axis=1)
        el = np.degrees(np.arcsin((d * up).sum(1) / dist))
        east = np.stack([-np.sin(lo), np.cos(lo), np.zeros_like(lo)], -1); north = np.cross(up, east)
        az = (np.degrees(np.arctan2((d * east).sum(1), (d * north).sum(1))) + 360) % 360
        dark = (up * sun).sum(1) < math.sin(math.radians(-6))
        vis = ok & (el > 10) & lit & dark
        passes = []
        idx = np.flatnonzero(vis)
        if len(idx):
            groups = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
            for g in groups:
                if len(g) < 3: continue
                k = g[np.argmax(el[g])]
                loc = lambda j: datetime.datetime.fromtimestamp(ts[j], datetime.timezone.utc) + datetime.timedelta(hours=tz)
                passes.append(dict(a=loc(g[0]), b=loc(g[-1]), m=loc(k), el=el[k], aza=az[g[0]], azb=az[g[-1]], dur=(ts[g[-1]] - ts[g[0]]) / 60))
        rumb = lambda a: RUMB[int((a + 11.25) // 22.5) % 16]
        rows = ''.join(
            f'<tr><td>{p["a"].day} {MON[p["a"].month - 1]}, {WD[p["a"].weekday()]}</td><td class="n">{p["a"]:%H:%M}–{p["b"]:%H:%M}</td>'
            f'<td class="n">{round(p["el"])}°</td><td>{rumb(p["aza"])} → {rumb(p["azb"])}</td><td class="n">{p["dur"]:.0f} мин</td>'
            f'<td>{"высоко, очень заметна" if p["el"] > 50 else "хорошо видна" if p["el"] > 25 else "низко над горизонтом"}</td></tr>'
            for p in passes)
        nxt = passes[0] if passes else None
        lead = (f'Ближайший видимый пролёт МКС над {gen}: {nxt["a"].day} {MON[nxt["a"].month - 1]} в {nxt["a"]:%H:%M} по местному времени, '
                f'высота до {round(nxt["el"])}°, с {rumb(nxt["aza"])} на {rumb(nxt["azb"])}.' if nxt else
                f'В ближайшие {DAYS} суток видимых пролётов МКС над {gen} нет: станция пролетает днём или в тени Земли. Загляните через несколько дней.')
        title = f'Когда пролетает МКС над {gen} — расписание видимых пролётов | Debris Globe'
        desc = (lead + f' Расписание на {DAYS} суток, обновляется ежедневно.')[:300]
        body = (f'<h1>Когда увидеть МКС над {E(gen)}</h1><div class="sub">{E(name)} · {lat:.2f}°, {lon:.2f}° · время местное (UTC{tz:+d})'
                f' · расчёт {stamp.day} {MON[stamp.month - 1]} {stamp:%H:%M} МСК</div>'
                f'<a class="cta" href="__BASE__/#sel=25544&amp;fol=1">Где МКС сейчас — на 3D-глобусе</a>'
                f'<div class="desc">{E(lead)}</div>'
                + (f'<table><tr><th>Дата</th><th>Время</th><th>Высота</th><th>Направление</th><th>Видна</th><th></th></tr>{rows}</table>' if passes else '')
                + '<h2 style="font-size:19px;font-weight:600">Как смотреть</h2><p>МКС видна невооружённым глазом как очень яркая звезда, которая ровно, без мигания, '
                  'движется по небу за несколько минут. Видно её только в сумерки и ночью, когда сама станция ещё освещена Солнцем: поэтому пролёты собираются в серии '
                  'по вечерам или по утрам. «Высота» — угол над горизонтом в наивысшей точке (90° — прямо над головой); направление — откуда появится и где скроется '
                  '(С — север, В — восток, Ю — юг, З — запад). Пролёты выше 40° видны даже в городе.</p>'
                  f'<p class="sub">Орбита МКС — по данным CelesTrak (эпоха {ep:%d.%m.%Y}, {age:.1f} сут назад). Станция иногда поднимает орбиту, '
                  'поэтому время может сдвинуться на минуту-две; страница пересчитывается каждый день.</p>'
                  '<h2 style="font-size:19px;font-weight:600">Другие города</h2><ul class="cols">'
                + ''.join(f'<li><a href="__BASE__/iss/{c[1]}.html">{E(c[0])}</a></li>' for c in CITIES if c[1] != slug) + '</ul>')
        crumbs = '<nav class="bc"><a href="__BASE__/iss/index.html">МКС над городами</a></nav>'
        open(os.path.join(OUT, slug + '.html'), 'w', encoding='utf-8').write(page(title, desc, f'iss/{slug}.html', body, crumbs))
        index_rows.append((name, slug, nxt))
    def when(x):
        return f'{x["a"].day} {MON[x["a"].month - 1]}, {x["a"]:%H:%M}' if x else 'в ближайшие дни не видна'
    lst = ''.join(f'<tr><td><a href="__BASE__/iss/{s}.html">{E(n)}</a></td><td>{when(x)}</td></tr>' for n, s, x in index_rows)
    body = ('<h1>Когда увидеть МКС: расписание по городам</h1><div class="sub">Видимые пролёты Международной космической станции на 10 суток вперёд, местное время</div>'
            '<a class="cta" href="__BASE__/#sel=25544&amp;fol=1">Где МКС сейчас — на 3D-глобусе</a>'
            f'<table><tr><th>Город</th><th>Ближайший видимый пролёт</th></tr>{lst}</table>'
            '<p class="sub">Нет вашего города? На 3D-глобусе откройте «Что надо мной» и выберите любое место — пролёты посчитаются для него.</p>')
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(
        page('Когда пролетает МКС — расписание видимых пролётов по городам | Debris Globe',
             'Когда увидеть МКС над вашим городом: видимые пролёты на 10 суток вперёд для городов России и СНГ. Время местное, обновляется ежедневно.',
             'iss/index.html', body))
    # сводка ближайших пролётов — для поста в Telegram (deploy/telegram_post.py)
    import json
    nxt = {s: dict(city=n, t=x['a'].strftime('%Y-%m-%dT%H:%M'), el=round(float(x['el'])), dur=round(float(x['dur'])),
                   frm=RUMB[int((x['aza'] + 11.25) // 22.5) % 16], to=RUMB[int((x['azb'] + 11.25) // 22.5) % 16]) if x else dict(city=n)
           for n, s, x in index_rows}
    json.dump(nxt, open(os.path.join(OUT, 'next.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'МКС: страниц городов {len(CITIES)}, эпоха орбиты {ep:%Y-%m-%d} ({age:.1f} сут)')


if __name__ == '__main__':
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
