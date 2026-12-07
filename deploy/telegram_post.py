#!/usr/bin/env python3
"""Ежедневная сводка Debris Globe в Telegram-канал.

  python deploy/telegram_post.py <адрес сайта>             отправить (нужны TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID)
  python deploy/telegram_post.py <адрес сайта> --dry-run   только показать текст

Берёт уже собранные данные из site/: число объектов, запуски на ближайшие сутки (launches.json), ближайший сход с орбиты
(decay.json), самое тесное сближение (conj.json), ближайший видимый пролёт МКС над Москвой и Петербургом (iss/next.json).
Токен бота и id канала — только в секретах GitHub (Settings → Secrets and variables → Actions), не в коде.
Без них скрипт ничего не отправляет и завершается без ошибки.
"""
import datetime, html, json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from build_pages import load, ru_name  # objects.bin + names.tsv

MSK = datetime.timezone(datetime.timedelta(hours=3))
MON = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
E = html.escape


def fmt(x):
    return f'{x:,.0f}'.replace(',', ' ')


def dt(ms):
    d = datetime.datetime.fromtimestamp(ms / 1000, MSK)
    return f'{d.day} {MON[d.month - 1]} {d:%H:%M}'


def jload(*p):
    try:
        return json.load(open(os.path.join(ROOT, 'site', *p), encoding='utf-8'))
    except Exception:
        return None


def message(base):
    meta, objs, _, _ = load()
    now = datetime.datetime.now(MSK)
    nm = lambda i: ru_name(objs[i]['name']) or objs[i]['name']
    inorb = [o for o in objs if o['status'] == 0]
    act = sum(1 for o in inorb if o['cat'] == 0)
    st = sum(1 for o in inorb if o['cat'] <= 1 and meta['mega'][o['mega']] == 'Starlink')
    L = [f'🛰 <b>Debris Globe — {now.day} {MON[now.month - 1]}</b>', '',
         f'На орбите: <b>{fmt(meta.get("inOrbit") or len(inorb))}</b> объектов, работающих спутников — {fmt(act)}, из них Starlink — {fmt(st)}.']
    la = jload('data', 'launches.json')
    if la and la.get('items'):
        soon = [x for x in la['items'] if x.get('net') and x.get('status') in ('Go', 'TBC')]
        soon = [x for x in soon if 0 <= (datetime.datetime.fromisoformat(x['net'].replace('Z', '+00:00')) - now).total_seconds() < 36 * 3600][:4]
        if soon:
            L += ['', '🚀 <b>Запуски в ближайшие сутки</b>']
            for x in soon:
                t = datetime.datetime.fromisoformat(x['net'].replace('Z', '+00:00')).astimezone(MSK)
                L.append(f'• {t.day} {MON[t.month - 1]} {t:%H:%M} МСК — {E(x.get("rocket") or "")}, {E(x.get("mission") or "груз не раскрыт")}'
                         + (' (ждёт подтверждения)' if x.get('status') == 'TBC' else ''))
    dc = jload('data', 'decay.json')
    if dc and dc.get('d'):
        ms = now.timestamp() * 1000
        heavy = [x for x in dc['d'] if x['t'] > ms and objs[x['i']]['cat'] != 0]
        heavy.sort(key=lambda x: (objs[x['i']]['cat'] == 3, x['t']))   # сначала спутники и ступени, потом обломки
        if heavy:
            L += ['', '🔥 <b>Скоро сойдут с орбиты</b> (оценка по торможению, ± сутки и больше)']
            for x in heavy[:3]:
                try: m = float(objs[x['i']]['mass'])
                except ValueError: m = 0
                L.append(f'• {E(nm(x["i"]))} — около {dt(x["t"])[:-6]}' + (f', {fmt(m)} кг' if m > 0 else ''))
    cj = jload('data', 'conj.json')
    if cj and cj.get('ev'):
        ms = now.timestamp() * 1000
        ev = sorted([e for e in cj['ev'] if e['t'] > ms], key=lambda e: e['d'])
        if ev:
            e = ev[0]
            sat = {o['norad']: o['i'] for o in objs if o['norad']}
            a, b = sat.get(e['a']), sat.get(e['b'])
            if a is not None and b is not None:
                L += ['', f'⚠️ <b>Самое тесное сближение</b> (расчёт по открытым орбитам, ориентировочно): {E(nm(a))} и {E(nm(b))} — '
                          f'{fmt(e["d"] * 1000)} м, {dt(e["t"])} МСК, высота {fmt(e["h"])} км.']
    iss = jload('iss', 'next.json')
    if iss:
        rows = []
        for slug in ('moskva', 'sankt-peterburg'):
            x = iss.get(slug)
            if x and x.get('t'):
                t = datetime.datetime.fromisoformat(x['t'])
                rows.append(f'• {E(x["city"])}: {t.day} {MON[t.month - 1]} в {t:%H:%M}, до {x["el"]}°, {x["frm"]} → {x["to"]}')
        if rows:
            L += ['', '👀 <b>Когда увидеть МКС</b>'] + rows + [f'<a href="{base}/iss/index.html">Другие города</a>']
    L += ['', f'<a href="{base}/">Открыть 3D-глобус</a> · <a href="{base}/catalog.html">Каталог</a>']
    return '\n'.join(L)


def main():
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    base = sys.argv[1].rstrip('/')
    text = message(base)
    if '--dry-run' in sys.argv:
        print(text); return
    tok, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        print('Telegram: нет TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID — пропускаю'); return
    data = urllib.parse.urlencode(dict(chat_id=chat, text=text, parse_mode='HTML', disable_web_page_preview='false')).encode()
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendMessage', data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        ok = json.loads(r.read().decode()).get('ok')
    print('Telegram: отправлено' if ok else 'Telegram: ошибка отправки')


if __name__ == '__main__':
    main()
