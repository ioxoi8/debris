"""Ближайшие запуски: Launch Library 2 (The Space Devs) -> site/data/launches.json.

  python tools/prepare_launches.py            # скачать с ll.thespacedevs.com (без ключа: до 15 запросов в час)
  python tools/prepare_launches.py raw.json   # взять уже скачанный ответ API (для проверки)

В файл идёт по запуску: name, net (UTC), status, prov, rocket, mission, type, orbit, pad, loc, cc, lat, lon, w0, w1.
Данные: The Space Devs, Launch Library 2 (https://thespacedevs.com) — бесплатный API, указывать источник.
"""
import json, os, sys, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'data', 'launches.json')
URL = 'https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=40&format=json'


def g(d, *path):
    for p in path:
        if not isinstance(d, dict): return None
        d = d.get(p)
    return d


def norm(r):
    f = lambda v: float(v) if v not in (None, '') else None
    return dict(name=r.get('name'), net=r.get('net'), status=g(r, 'status', 'abbrev'), prov=g(r, 'launch_service_provider', 'name'),
                rocket=g(r, 'rocket', 'configuration', 'full_name'), mission=g(r, 'mission', 'name'), type=g(r, 'mission', 'type'),
                orbit=g(r, 'mission', 'orbit', 'abbrev'), pad=g(r, 'pad', 'name'), loc=g(r, 'pad', 'location', 'name'),
                cc=g(r, 'pad', 'location', 'country_code'), lat=f(g(r, 'pad', 'latitude')), lon=f(g(r, 'pad', 'longitude')),
                w0=r.get('window_start'), w1=r.get('window_end'))


def main():
    if len(sys.argv) > 1:
        raw = json.load(open(sys.argv[1], encoding='utf-8'))
    else:
        req = urllib.request.Request(URL, headers={'User-Agent': 'DebrisGlobe/1.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = json.loads(r.read().decode('utf-8'))
    rows = raw.get('results') if isinstance(raw, dict) else raw
    if not isinstance(rows, list) or not rows: raise SystemExit('нет списка запусков в ответе')
    items = [norm(r) if isinstance(r.get('pad'), dict) or 'launch_service_provider' in r else r for r in rows]   # ответ API или уже готовый список
    items = [x for x in items if x.get('net')]
    items.sort(key=lambda x: x['net'])
    out = dict(src='The Space Devs — Launch Library 2', fetched=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), items=items)
    with open(OUT + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(',', ':'))
    os.replace(OUT + '.tmp', OUT)
    print(f'запусков: {len(items)} -> {OUT}')


if __name__ == '__main__':
    main()
