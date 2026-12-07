"""Опасные сближения: поиск пар объектов, которые пройдут ближе LIMIT км друг от друга.

Берёт свежие орбиты из site/data/gp.json (их пишет prepare_gcat.py), считает SGP4 для всех объектов
с шагом STEP секунд на HOURS часов вперёд и пишет site/data/conj.json.

  python tools/prepare_conj.py [часов=72] [начало=сейчас, ISO UTC]

Алгоритм (как у CelesTrak SOCRATES, но проще):
  1. на каждом шаге — пары ближе R_SCREEN км (k-d дерево);
  2. для пары — момент наибольшего сближения по линейному относительному движению в пределах шага;
  3. для лучших кандидатов (< LIMIT_REFINE км) — уточнение точным SGP4 с шагом 0,05 с вокруг этого момента.
Пары с относительной скоростью < 50 м/с не берём: это строй (соседи в одной плоскости Starlink) или стыковка (МКС с кораблями).
Пары двух работающих спутников одной группировки (Starlink–Starlink и т. п.) в список не идут, только считаются:
их разводит сам оператор (у Starlink — автоматически), а по открытым орбитам их «сближения» — в основном погрешность,
иначе они занимали бы >90% списка.
Точность открытых орбит (GP/TLE) — порядка километра и хуже через несколько суток; это обзор, а не прогноз для операторов.
"""
import json, os, struct, sys, time
from datetime import datetime, timedelta, timezone
import numpy as np
from scipy.spatial import cKDTree
from sgp4.api import Satrec, SatrecArray, WGS72, jday

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site', 'data')
STEP = 10.0            # с
R_SCREEN = 80.0        # км: при шаге 10 с и скорости до 15 км/с сближение < 5 км не проскочит
LIMIT = 5.0            # км: что попадает в список
LIMIT_REFINE = 8.0     # км: кого уточнять точным SGP4
VMIN = 0.05            # км/с
CHUNK = 180            # шагов за раз (30 мин): ~100 МБ на позиции и скорости
KEEP = 300             # сколько ближайших сближений записать
KEEP_UNC = 150         # и сколько ближайших с неуправляемыми (и отдельно — где оба неуправляемые)


def satrec(r, ix):
    ep = datetime.fromisoformat(r[ix['EPOCH']])
    jd, fr = jday(ep.year, ep.month, ep.day, ep.hour, ep.minute, ep.second + ep.microsecond / 1e6)
    s = Satrec()
    tw = 2 * np.pi
    s.sgp4init(WGS72, 'i', int(r[ix['NORAD_CAT_ID']]), (jd + fr) - 2433281.5, r[ix['BSTAR']],
               r[ix['MEAN_MOTION_DOT']] * tw / 1440 ** 2, r[ix['MEAN_MOTION_DDOT']] * tw / 1440 ** 3,
               r[ix['ECCENTRICITY']], np.radians(r[ix['ARG_OF_PERICENTER']]), np.radians(r[ix['INCLINATION']]),
               np.radians(r[ix['MEAN_ANOMALY']]), r[ix['MEAN_MOTION']] * tw / 1440, np.radians(r[ix['RA_OF_ASC_NODE']]))
    return s


def refine(sa, sb, t_unix):
    """Точный момент и расстояние: SGP4 обоих объектов на сетке ±12 с, затем ±0,1 с с шагом 5 мс."""
    best = None
    for half, n in ((12.0, 481), (0.12, 49)):
        ts = (best[0] if best else t_unix) + np.linspace(-half, half, n)
        jd = np.floor(ts / 86400) + 2440587.5
        fr = ts / 86400 - np.floor(ts / 86400)
        ea, ra, va = sa.sgp4_array(jd, fr)
        eb, rb, vb = sb.sgp4_array(jd, fr)
        d = np.linalg.norm(ra - rb, axis=1)
        d[(ea != 0) | (eb != 0)] = np.inf
        k = int(np.argmin(d))
        best = (ts[k], float(d[k]), float(np.linalg.norm(va[k] - vb[k])), ra[k])
    return best


def main():
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 72.0
    t0 = (datetime.fromisoformat(sys.argv[2].replace('Z', '+00:00')) if len(sys.argv) > 2
          else datetime.now(timezone.utc).replace(second=0, microsecond=0))
    g = json.load(open(os.path.join(SITE, 'gp.json'), encoding='utf-8'))
    ix = {k: i for i, k in enumerate(g['f'])}
    rows = g['d']
    sats = [satrec(r, ix) for r in rows]
    idx = np.array([r[ix['idx']] for r in rows])
    A = SatrecArray(sats)
    # категория и группировка из objects.bin (формат — в meta.json, поле layout)
    b = open(os.path.join(SITE, 'objects.bin'), 'rb').read()
    N = struct.unpack('<I', b[4:8])[0]
    o = 8 + 7 * 4 * N
    cat_all = np.frombuffer(b[o:o + N], np.uint8)
    mega_all = np.frombuffer(b[o + 3 * N:o + 4 * N], np.uint8)
    grp = np.where((cat_all[idx] == 0) & (mega_all[idx] > 0), mega_all[idx].astype(int), -1)  # -1: не «работающий в группировке»
    intra = set()
    n_steps = int(hours * 3600 / STEP)
    t0u = t0.timestamp()
    best = {}  # (i, j) -> (dmin, t, vrel)
    clock = time.time()
    for c0 in range(0, n_steps, CHUNK):
        ts = t0u + (np.arange(c0, min(n_steps, c0 + CHUNK))) * STEP
        jd = np.floor(ts / 86400) + 2440587.5
        fr = ts / 86400 - np.floor(ts / 86400)
        e, r, v = A.sgp4(jd, fr)
        for k in range(len(ts)):
            ok = np.nonzero((e[:, k] == 0) & np.isfinite(r[:, k, 0]))[0]
            P = r[ok, k]
            pairs = cKDTree(P).query_pairs(R_SCREEN, output_type='ndarray')
            if not len(pairs):
                continue
            a, b = ok[pairs[:, 0]], ok[pairs[:, 1]]
            dr = r[a, k] - r[b, k]
            dv = v[a, k] - v[b, k]
            vv = np.einsum('ij,ij->i', dv, dv)
            keep = vv > VMIN ** 2
            a, b, dr, dv, vv = a[keep], b[keep], dr[keep], dv[keep], vv[keep]
            same = (grp[a] >= 0) & (grp[a] == grp[b])
            if same.any():
                ta = np.clip(-np.einsum('ij,ij->i', dr[same], dv[same]) / vv[same], -STEP / 2, STEP / 2)
                ds = np.linalg.norm(dr[same] + dv[same] * ta[:, None], axis=1)
                for x, y, t_ in zip(a[same][ds < LIMIT], b[same][ds < LIMIT], (ts[k] + ta[ds < LIMIT]) // 600):
                    intra.add((min(x, y), max(x, y), t_))
                a, b, dr, dv, vv = a[~same], b[~same], dr[~same], dv[~same], vv[~same]
            tau = np.clip(-np.einsum('ij,ij->i', dr, dv) / vv, -STEP / 2, STEP / 2)
            dm = np.linalg.norm(dr + dv * tau[:, None], axis=1)
            sel = np.nonzero(dm < LIMIT_REFINE)[0]
            for m in sel:
                key = (int(a[m]), int(b[m])) if a[m] < b[m] else (int(b[m]), int(a[m]))
                tc = ts[k] + tau[m]
                old = best.get(key)
                # одна пара может сближаться несколько раз — храним каждое сближение отдельно (разнесённые > 10 мин)
                if old is None:
                    best[key] = [(float(dm[m]), float(tc), float(np.sqrt(vv[m])))]
                else:
                    for q, (d0, t0_, _) in enumerate(old):
                        if abs(t0_ - tc) < 600:
                            if dm[m] < d0:
                                old[q] = (float(dm[m]), float(tc), float(np.sqrt(vv[m])))
                            break
                    else:
                        old.append((float(dm[m]), float(tc), float(np.sqrt(vv[m]))))
        print(f'  {min(n_steps, c0 + CHUNK) * STEP / 3600:5.1f} ч из {hours:.0f}, кандидатов {sum(len(x) for x in best.values())}, {time.time() - clock:.0f} с', flush=True)
    events = []
    for (i, j), lst in best.items():
        for d0, tc, vr in lst:
            t, d, vrel, rpos = refine(sats[i], sats[j], tc)
            if d < LIMIT and vrel > VMIN:
                rr = float(np.linalg.norm(rpos))
                events.append(dict(a=int(idx[i]), b=int(idx[j]), t=round(t * 1000), d=round(d, 3), v=round(vrel, 3),
                                   h=round(rr - 6371.0, 1), lat=round(float(np.degrees(np.arcsin(rpos[2] / rr))), 2)))
    events.sort(key=lambda x: x['d'])
    # в файл: KEEP ближайших + ближайшие с неуправляемыми участниками (мёртвые, ступени, обломки — им не увернуться)
    unc = [e for e in events if cat_all[e['a']] != 0 or cat_all[e['b']] != 0]
    both = [e for e in unc if cat_all[e['a']] != 0 and cat_all[e['b']] != 0]
    seen, keep = set(), []
    for e in events[:KEEP] + unc[:KEEP_UNC] + both[:KEEP_UNC]:
        k = (e['a'], e['b'], e['t'])
        if k not in seen:
            seen.add(k); keep.append(e)
    keep.sort(key=lambda x: x['d'])
    total = len(events)
    by_lim = {str(L): sum(1 for x in events if x['d'] < L) for L in (1, 2, 5)}
    out = dict(src='CelesTrak GP, SGP4; расчёт prepare_conj.py', t0=round(t0u * 1000), hours=hours, limit=LIMIT,
               gpNewest=g.get('newest'), objects=len(sats), total=total, byLimit=by_lim, intra=len(intra), unc=len(unc), both=len(both), ev=keep)
    with open(os.path.join(SITE, 'conj.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'сближений < {LIMIT} км за {hours:.0f} ч: {total} (< 1 км: {by_lim["1"]}, < 2 км: {by_lim["2"]}); с неуправляемыми {len(unc)}, оба неуправляемые {len(both)}; записано {len(keep)}; внутри группировок (не в списке) ~{len(intra)}; {time.time() - clock:.0f} с')


if __name__ == '__main__':
    main()
