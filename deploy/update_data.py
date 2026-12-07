#!/usr/bin/env python3
"""Debris Globe — обновление каталога GCAT (Windows / Mac / Linux, только стандартный Python 3).

  python deploy/update_data.py               обновить сейчас
  python deploy/update_data.py --if-older 20 обновить, только если данным больше 20 часов
  python deploy/update_data.py --web /var/www/debris   и скопировать сайт в папку веб-сервера

Скачивает satcat.tsv, currentcat.tsv, active.tsv с planet4589.org, проверяет их,
свежие орбиты CelesTrak и (если есть логин) Space-Track, пересобирает site/data
(tools/prepare_gcat.py, prepare_decay.py, prepare_conj.py, prepare_launches.py) и site/index.html (tools/build.py).
При любой ошибке старые данные остаются на месте.

Space-Track (полный каталог орбит: реальные положения у всех ~30 тыс. объектов, а не только у
работающих и трёх облаков обломков). Нужна бесплатная регистрация на https://www.space-track.org .
Логин и пароль — НЕ в коде и не в архиве проекта, один из способов:
  * переменные окружения SPACETRACK_USER и SPACETRACK_PASS;
  * файл data/spacetrack.txt: первая строка — логин (e-mail), вторая — пароль
    (файл только на вашем компьютере; не пересылайте его и не кладите в архивы).
Без логина Space-Track просто пропускается. По правилам Space-Track запрашиваем не чаще раза в 3 часа.
ВАЖНО: соглашение Space-Track запрещает передавать полученные данные третьим лицам без разрешения
(Orbital Data Request). Глобус с этими орбитами — для себя. Если сайт открыт другим (--web на
публичный сервер), запускайте с --no-spacetrack: тогда в site/data попадут только орбиты CelesTrak.
"""
import argparse, http.cookiejar, json, os, shutil, subprocess, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://planet4589.org/space/gcat/tsv'
# Свежие орбиты CelesTrak (CSV/OMM — TLE не годится для 6-значных номеров с июля 2026).
# Правила CelesTrak: одну и ту же группу не чаще раза в 2 часа.
GP_GROUPS = ['active', 'last-30-days', 'fengyun-1c-debris', 'iridium-33-debris', 'cosmos-2251-debris']
GP_URL = 'https://celestrak.org/NORAD/elements/gp.php?GROUP={}&FORMAT=csv'
FILES = {'satcat.tsv': BASE + '/cat/satcat.tsv',
         'currentcat.tsv': BASE + '/derived/currentcat.tsv',
         'active.tsv': BASE + '/derived/active.tsv'}

# Space-Track: вход по логину, один запрос GP (все объекты, ещё не сошедшие с орбиты, с эпохой за 30 суток), выход
ST_BASE = os.environ.get('SPACETRACK_BASE', 'https://www.space-track.org')
ST_QUERY = '/basicspacedata/query/class/gp/DECAY_DATE/null-val/EPOCH/%3Enow-30/orderby/NORAD_CAT_ID%20asc/format/csv'
ST_MIN_AGE_H = 3
# прогнозы схода: decay — прогнозы и подтверждения (за ~60 суток до входа), tip — уточнённые сообщения TIP за последние ~4 суток
# (время входа ± окно, точка над Землёй). Берём записи с датой схода от «сутки назад» и позже.
ST_DECAY = '/basicspacedata/query/class/decay/DECAY_EPOCH/%3Enow-1/orderby/DECAY_EPOCH%20asc/format/json'
ST_TIP = '/basicspacedata/query/class/tip/DECAY_EPOCH/%3Enow-1/orderby/MSG_EPOCH%20desc/format/json'

def st_credentials():
    u, p = os.environ.get('SPACETRACK_USER'), os.environ.get('SPACETRACK_PASS')
    if u and p: return u, p
    fn = os.path.join(ROOT, 'data', 'spacetrack.txt')
    if os.path.exists(fn):
        lines = [l.strip() for l in open(fn, encoding='utf-8-sig') if l.strip()]
        if len(lines) >= 2: return lines[0], lines[1]
    return None

def st_fetch(dst, tmp, reentry_dst=None):
    """Скачать полный каталог GP со Space-Track в dst (CSV) и, если задан reentry_dst, прогнозы схода (JSON).
    Всё за один вход. Возвращает (число строк GP, число прогнозов) или бросает исключение."""
    cred = st_credentials()
    if not cred: return None
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [('User-Agent', 'DebrisGlobe/1.0')]
    body = urllib.parse.urlencode({'identity': cred[0], 'password': cred[1]}).encode()
    with op.open(ST_BASE + '/ajaxauth/login', data=body, timeout=60) as r:
        ans = r.read(2000)
    if b'"Login":"Failed"' in ans or not any(c.name for c in jar):
        raise RuntimeError('Space-Track: вход не удался — проверьте логин и пароль')
    path = os.path.join(tmp, 'spacetrack.csv')
    nre = None
    try:
        with op.open(ST_BASE + ST_QUERY, timeout=600) as r, open(path, 'wb') as f:
            shutil.copyfileobj(r, f)
        if reentry_dst:
            try:
                got = {}
                for key, q in (('decay', ST_DECAY), ('tip', ST_TIP)):
                    with op.open(ST_BASE + q, timeout=120) as r:
                        v = json.loads(r.read().decode('utf-8'))
                    if not isinstance(v, list): raise RuntimeError(f'{key}: ответ не список')
                    got[key] = v
                got['fetched'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
                with open(reentry_dst + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump(got, f, ensure_ascii=False)
                os.replace(reentry_dst + '.tmp', reentry_dst)
                nre = (len(got['decay']), len(got['tip']))
            except Exception as e:
                log(f'  Space-Track: прогнозы схода не получены ({e}), оставляю прежние')
    finally:
        try: op.open(ST_BASE + '/ajaxauth/logout', timeout=30).read()
        except Exception: pass
    with open(path, 'rb') as f:
        head = f.read(4000)
    if b'NORAD_CAT_ID' not in head or b'MEAN_MOTION' not in head:
        raise RuntimeError('Space-Track: ответ не похож на CSV с орбитами (' + head[:120].decode('utf-8', 'replace') + ')')
    with open(path, 'rb') as f:
        n = sum(1 for _ in f) - 1
    if n < 5000:
        raise RuntimeError(f'Space-Track: всего {n} строк — подозрительно мало')
    os.replace(path, dst)
    return n, nre

def log(*a):
    print(time.strftime('%Y-%m-%d %H:%M:%S'), *a, flush=True)

def fetch(name, url, tmp):
    path = os.path.join(tmp, name)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'DebrisGlobe/1.0'})
            with urllib.request.urlopen(req, timeout=300) as r, open(path, 'wb') as f:
                shutil.copyfileobj(r, f)
            break
        except Exception as e:
            log(f'  {name}: попытка {attempt + 1} не удалась: {e}')
            if attempt == 2: raise
            time.sleep(10)
    if name.endswith('.csv'):
        with open(path, 'rb') as f:
            head = f.read(200)
        if b'NORAD_CAT_ID' not in head:
            raise RuntimeError(f'{name} не похож на CSV CelesTrak')
        log(f'  {name}: {os.path.getsize(path) // 1024} КБ')
        return
    with open(path, 'rb') as f:
        if not f.read(6).startswith(b'#JCAT'):
            raise RuntimeError(f'{name} не похож на таблицу GCAT')
    with open(path, 'rb') as f:
        n = sum(1 for _ in f)
    if n < 1000:
        raise RuntimeError(f'{name}: всего {n} строк — подозрительно мало')
    log(f'  {name}: {n} строк')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--if-older', type=float, default=0, help='обновлять, только если данным больше N часов')
    ap.add_argument('--web', help='папка веб-сервера, куда скопировать сайт')
    ap.add_argument('--no-spacetrack', action='store_true', help='не брать орбиты Space-Track (для сайта, открытого другим людям)')
    ap.add_argument('--conj-hours', type=float, default=72, help='на сколько часов вперёд искать сближения')
    ap.add_argument('--base-url', help='публичный адрес сайта (https://…) — вписать в превью ссылок, sitemap.xml и robots.txt копии из --web')
    ap.add_argument('--offline', action='store_true', help='ничего не скачивать: пересобрать сайт из уже скачанных файлов (для проверки)')
    a = ap.parse_args()

    meta = os.path.join(ROOT, 'site', 'data', 'meta.json')
    if a.if_older and os.path.exists(meta):
        age = (time.time() - os.path.getmtime(meta)) / 3600
        if age < a.if_older:
            log(f'данные свежие ({age:.1f} ч), обновление не нужно')
            return
    tmp = os.path.join(ROOT, 'data', 'tmp')
    os.makedirs(tmp, exist_ok=True)
    if a.offline:
        log('без скачивания (--offline): пересобираю из того, что уже есть в data/')
        return rebuild(a, meta)
    log('обновление GCAT…')
    try:
        for name, url in FILES.items():
            fetch(name, url, tmp)
    except Exception as e:
        log('ОШИБКА скачивания, оставляю старые данные:', e)
        sys.exit(1)
    for name in FILES:
        os.replace(os.path.join(tmp, name), os.path.join(ROOT, 'data', name))
    gpdir = os.path.join(ROOT, 'data', 'gp')
    os.makedirs(gpdir, exist_ok=True)
    for g in GP_GROUPS:
        dst = os.path.join(gpdir, g + '.csv')
        if os.path.exists(dst) and time.time() - os.path.getmtime(dst) < 2 * 3600:
            log(f'  {g}.csv: моложе 2 ч, не трогаю'); continue
        try:
            fetch(g + '.csv', GP_URL.format(g), tmp)
            os.replace(os.path.join(tmp, g + '.csv'), dst)
        except Exception as e:
            log(f'  {g}.csv: не скачалось ({e}), оставляю прежний')

    st_dst = os.path.join(gpdir, 'spacetrack.csv')
    st_re = os.path.join(ROOT, 'data', 'spacetrack-reentry.json')
    if a.no_spacetrack:
        if os.path.exists(st_dst):
            os.replace(st_dst, os.path.join(ROOT, 'data', 'spacetrack-off.csv'))
            log('  Space-Track выключен (--no-spacetrack): его файл убран из data/gp')
        if os.path.exists(st_re):
            os.replace(st_re, os.path.join(ROOT, 'data', 'spacetrack-reentry-off.json'))
    elif st_credentials() is None:
        log('  Space-Track: логина нет (data/spacetrack.txt или SPACETRACK_USER/SPACETRACK_PASS) — пропускаю')
    elif os.path.exists(st_dst) and time.time() - os.path.getmtime(st_dst) < ST_MIN_AGE_H * 3600:
        log(f'  spacetrack.csv: моложе {ST_MIN_AGE_H} ч, не трогаю')
    else:
        try:
            off = os.path.join(ROOT, 'data', 'spacetrack-off.csv')
            if os.path.exists(off): os.remove(off)
            n, nre = st_fetch(st_dst, tmp, st_re)
            log(f'  spacetrack.csv: {n} объектов (только для себя: правила Space-Track запрещают передавать данные другим)')
            if nre: log(f'  spacetrack-reentry.json: прогнозов схода {nre[0]}, сообщений TIP {nre[1]}')
        except Exception as e:
            log(f'  Space-Track: не получилось ({e}), беру прежний файл, если он есть')

    rebuild(a, meta)


def rebuild(a, meta):
    py = sys.executable
    tools = [('prepare_decay.py', []), ('prepare_conj.py', [str(a.conj_hours)])]
    if not a.offline: tools.append(('prepare_launches.py', []))
    subprocess.run([py, os.path.join('tools', 'prepare_gcat.py'), 'data', os.path.join('site', 'data')], cwd=ROOT, check=True)
    # сход с орбиты — секунды; сближения — несколько минут (нужны numpy, scipy, sgp4: pip install numpy scipy sgp4)
    # запуски — Launch Library 2 (The Space Devs), без ключа до 15 запросов в час
    for tool, args in tools:
        try:
            subprocess.run([py, os.path.join('tools', tool)] + args, cwd=ROOT, check=True)
        except Exception as e:
            log(f'  {tool}: не получилось ({e}), оставляю прежние данные')
    subprocess.run([py, os.path.join('tools', 'build.py')], cwd=ROOT, check=True)
    # страницы для поисковиков: объекты, серии, каталог, sitemap.xml (адрес вписывает deploy/site_meta.py)
    # описания из Википедии (раз в неделю, кэш data/wiki_cache.json), «Когда увидеть МКС» — до build_pages (он собирает sitemap)
    for tool in (() if a.offline else ('prepare_wiki.py',)) + ('build_passes.py', 'build_pages.py'):
        try:
            subprocess.run([py, os.path.join('tools', tool)], cwd=ROOT, check=True)
        except Exception as e:
            log(f'  {tool}: не получилось ({e})')

    if a.web:
        # весь site/ кроме промежуточных файлов (их заменяют .b64.txt и names.txt); текстуры копируются, только если их ещё нет
        skip = {os.path.join('data', 'objects.bin'), os.path.join('data', 'names.tsv')}
        for dp, dns, fns in os.walk(os.path.join(ROOT, 'site')):
            rel = os.path.relpath(dp, os.path.join(ROOT, 'site'))
            os.makedirs(os.path.join(a.web, rel), exist_ok=True)
            for fn in fns:
                r = os.path.normpath(os.path.join(rel, fn))
                if r in skip: continue
                dst = os.path.join(a.web, r)
                if r.split(os.sep)[0] in ('tex', 'models') and os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(os.path.join(dp, fn)): continue
                shutil.copy2(os.path.join(dp, fn), dst)
        log(f'  сайт скопирован в {a.web}')
        if a.base_url:
            subprocess.run([sys.executable, os.path.join(ROOT, 'deploy', 'site_meta.py'), a.web, a.base_url], check=True)
    m = json.load(open(meta, encoding='utf-8'))
    log(f"готово: {m['updated']} | объектов {m['count']} | на орбите {m['inOrbit']}")

if __name__ == '__main__':
    main()
