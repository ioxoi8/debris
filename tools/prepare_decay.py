"""Кто скоро сойдёт с орбиты: оценка по свежим орбитам CelesTrak (site/data/gp.json) -> site/data/decay.json.

  python tools/prepare_decay.py

Оценка грубая (как «на глаз» у баллистиков): из MEAN_MOTION_DOT (скорость роста среднего движения) получаем,
как быстро снижается орбита сейчас, dh/dt = -(2/3)·a/n·dn/dt; плотность атмосферы падает с высотой
экспоненциально с масштабом H, поэтому до входа в плотные слои (~120 км) осталось примерно
t ≈ H/|dh/dt|·(1 − e^(−(h−120)/H)). Реальная дата зависит от солнечной активности и ориентации объекта —
ошибка в разы на сроках в месяцы и ±сутки на последних днях. Только почти круговые орбиты (апогей < 700 км).

Если есть data/spacetrack-reentry.json (его скачивает deploy/update_data.py при логине Space-Track),
в decay.json добавляется поле off — официальные прогнозы схода: сообщения TIP (время ± окно, точка над Землёй)
и прогнозы decay. Эти данные — только для себя (правила Space-Track).
"""
import json, math, os, struct
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site', 'data')
MU, RE = 398600.4418, 6378.135
HTAB = [(120, 8), (150, 22), (200, 37), (250, 45), (300, 53), (350, 56), (400, 59), (450, 62), (500, 65), (600, 70), (700, 75)]


def scale_h(h):
    if h <= HTAB[0][0]: return HTAB[0][1]
    for (h0, s0), (h1, s1) in zip(HTAB, HTAB[1:]):
        if h <= h1: return s0 + (s1 - s0) * (h - h0) / (h1 - h0)
    return HTAB[-1][1]


def st_time(v):
    if not v: return None
    v = str(v).strip().replace(' ', 'T')
    try:
        d = datetime.fromisoformat(v[:19])
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc).timestamp()


def official(sat2idx, now):
    fn = os.path.join(ROOT, 'data', 'spacetrack-reentry.json')
    if not os.path.exists(fn): return [], None
    try:
        js = json.load(open(fn, encoding='utf-8'))
    except Exception as e:
        print('spacetrack-reentry.json не читается:', e); return [], None
    best = {}
    for src in ('decay', 'tip'):
        for r in js.get(src) or []:
            if src == 'decay' and str(r.get('MSG_TYPE', 'Prediction')).lower().startswith('hist'): continue
            try: n = int(r.get('NORAD_CAT_ID'))
            except (TypeError, ValueError): continue
            t, m = st_time(r.get('DECAY_EPOCH')), st_time(r.get('MSG_EPOCH')) or 0
            if t is None or t < now - 86400 or n not in sat2idx: continue
            e = dict(i=sat2idx[n], n=n, t=round(t * 1000), m=round(m * 1000), s=src)
            if src == 'tip':
                for k, kk in (('WINDOW', 'w'), ('LAT', 'lat'), ('LON', 'lon')):
                    try: e[kk] = float(r.get(k))
                    except (TypeError, ValueError): pass
                if r.get('DIRECTION'): e['dir'] = str(r['DIRECTION'])
                if str(r.get('HIGH_INTEREST', '')).upper() in ('Y', 'YES', 'TRUE', '1'): e['hi'] = 1
            old = best.get(n)
            # TIP точнее прогноза decay; среди одинаковых — самое свежее сообщение
            if old is None or (e['s'] == 'tip') > (old['s'] == 'tip') or (e['s'] == old['s'] and e['m'] > old['m']):
                best[n] = e
    return sorted(best.values(), key=lambda x: x['t']), js.get('fetched')


def main():
    g = json.load(open(os.path.join(SITE, 'gp.json'), encoding='utf-8'))
    ix = {k: i for i, k in enumerate(g['f'])}
    out = []
    for r in g['d']:
        n = r[ix['MEAN_MOTION']]; e = r[ix['ECCENTRICITY']]; nd = r[ix['MEAN_MOTION_DOT']]
        if nd <= 0 or n < 14.5: continue                      # n < 14,5 об/сут — выше ~800 км, не интересно
        a = (MU / (n * 2 * math.pi / 86400) ** 2) ** (1 / 3)
        peri, apo = a * (1 - e) - RE, a * (1 + e) - RE
        if apo > 700 or peri > 450: continue
        h = (peri + apo) / 2
        dadt = -(2 / 3) * a / n * (2 * nd)                   # км/сут; в OMM MEAN_MOTION_DOT = ṅ/2, об/сут²
        if dadt >= 0: continue
        H = scale_h(h)
        days = H / -dadt * (1 - math.exp(-max(0.0, h - 120) / H))
        ep = datetime.fromisoformat(r[ix['EPOCH']]).replace(tzinfo=timezone.utc)
        t = ep.timestamp() + days * 86400
        out.append(dict(i=int(r[ix['idx']]), t=round(t * 1000), ep=round(ep.timestamp() * 1000), p=round(peri, 1), a=round(apo, 1),
                        r=round(-dadt, 3)))
    out.sort(key=lambda x: x['t'])
    # работающие часто снижаются двигателем (Starlink уводят с орбиты сотнями) — их список длинный;
    # неуправляемые (мёртвые, ступени, обломки) берём отдельно, чтобы не потерялись
    bb = open(os.path.join(SITE, 'objects.bin'), 'rb').read()
    N = struct.unpack('<I', bb[4:8])[0]
    cat = bb[8 + 28 * N:8 + 29 * N]
    unc = [x for x in out if cat[x['i']] != 0]
    sat = struct.unpack('<%dI' % N, bb[8 + 24 * N:8 + 28 * N])
    sat2idx = {v: i for i, v in enumerate(sat) if v}
    off, fetched = official(sat2idx, datetime.now(timezone.utc).timestamp())
    keep = {id(x): x for x in out[:200] + unc[:150]}
    sel = sorted(keep.values(), key=lambda x: x['t'])
    res = dict(src='CelesTrak GP: MEAN_MOTION_DOT; оценка prepare_decay.py', made=round(datetime.now(timezone.utc).timestamp() * 1000),
               gpNewest=g.get('newest'), n=len(out), unc=len(unc), d=sel)
    if off: res.update(off=off[:150], offFetched=fetched, offSrc='Space-Track (decay, TIP)')
    with open(os.path.join(SITE, 'decay.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    soon = sum(1 for x in out if x['t'] < res['made'] + 30 * 86400e3)
    print(f'снижающихся (апогей < 700 км): {len(out)}; по оценке сойдут за 30 дней: {soon}; неуправляемых {len(unc)}; записано {len(sel)}' + (f'; официальных прогнозов Space-Track: {len(off)}' if off else ''))


if __name__ == '__main__':
    main()
