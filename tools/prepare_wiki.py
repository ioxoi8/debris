#!/usr/bin/env python3
"""Debris Globe — короткие описания спутников из Википедии (через Викиданные).

  python tools/prepare_wiki.py            # site/data/wiki/<N>.json и site/data/wiki/index.json

1. Викиданные (SPARQL): все элементы со свойством P377 (номер NORAD) и ссылками на статьи русской и английской Википедии.
2. Википедия (MediaWiki API, prop=extracts): вводный абзац статьи, обрезанный до ~4 предложений.
3. Только объекты из нашего каталога; файлы по 2000 номеров NORAD (карточка грузит нужный файл, когда его открывают).

Тексты Википедии — по лицензии CC BY-SA 4.0: в карточке и на страницах стоит ссылка на статью и лицензию.
Кэш: data/wiki_cache.json (на GitHub — actions/cache, обновляется раз в неделю), без сети берётся он.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'data', 'wiki')
CACHE = os.path.join(ROOT, 'data', 'wiki_cache.json')
UA = 'DebrisGlobe/1.0 (https://github.com; space debris visualisation) python-urllib'
SPARQL = 'https://query.wikidata.org/sparql'
Q = """SELECT ?norad ?ru ?en WHERE {
  ?item wdt:P377 ?norad .
  OPTIONAL { ?ru schema:about ?item ; schema:isPartOf <https://ru.wikipedia.org/> . }
  OPTIONAL { ?en schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
  FILTER(BOUND(?ru) || BOUND(?en))
}"""
SHARD = 2000
MAXLEN = 700
CACHE_DAYS = 7


def get(url, data=None, accept='application/json'):
    req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, 'Accept': accept})
    for k in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if k == 2: raise
            time.sleep(5 * (k + 1))


def title_of(url):
    return urllib.parse.unquote(url.rsplit('/wiki/', 1)[1]).replace('_', ' ')


def trim(t):
    t = re.sub(r'\s*\([^()]*\)', '', t or '')          # убрать скобки с транскрипциями и датами
    t = re.sub(r'\s+', ' ', t).strip()
    if len(t) <= MAXLEN: return t
    cut = t[:MAXLEN]
    k = max(cut.rfind('. '), cut.rfind('.» '))
    return (cut[:k + 1] if k > 200 else cut.rsplit(' ', 1)[0] + '…')


def extracts(lang, titles):
    """{заголовок: текст} для списка заголовков; по 20 за запрос (ограничение prop=extracts)."""
    out = {}
    api = f'https://{lang}.wikipedia.org/w/api.php'
    for k in range(0, len(titles), 20):
        part = titles[k:k + 20]
        q = dict(action='query', prop='extracts', exintro=1, explaintext=1, exsentences=5, exlimit=20, redirects=1,
                 format='json', formatversion=2, titles='|'.join(part))
        j = get(api + '?' + urllib.parse.urlencode(q))
        norm = {x['to']: x['from'] for x in (j.get('query', {}).get('normalized') or [])}
        redir = {x['to']: x['from'] for x in (j.get('query', {}).get('redirects') or [])}
        for p in j.get('query', {}).get('pages', []):
            t = p.get('title'); src = redir.get(t, t); src = norm.get(src, src)
            if p.get('extract'): out[src] = trim(p['extract'])
        time.sleep(0.2)
        if k and k % 400 == 0: print(f'  {lang}: {k} из {len(titles)}', flush=True)
    return out


def fetch(norads):
    j = get(SPARQL + '?' + urllib.parse.urlencode(dict(query=Q, format='json')), accept='application/sparql-results+json')
    links = {}
    for b in j['results']['bindings']:
        try: n = int(b['norad']['value'])
        except ValueError: continue
        if n not in norads: continue
        e = links.setdefault(n, {})
        for lang in ('ru', 'en'):
            if lang in b and lang not in e: e[lang] = title_of(b[lang]['value'])
    print(f'Викиданные: объектов каталога со статьями — {len(links)}')
    res = {}
    for lang in ('ru', 'en'):
        tl = sorted({e[lang] for e in links.values() if lang in e})
        ex = extracts(lang, tl)
        print(f'  {lang}: статей {len(tl)}, с текстом {len(ex)}')
        for n, e in links.items():
            if lang in e and e[lang] in ex:
                res.setdefault(str(n), {})[lang] = [ex[e[lang]], e[lang]]
    return res


def main():
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from build_pages import load
    _, objs, _, _ = load()
    norads = {o['norad'] for o in objs if o['norad'] and (o['status'] == 0 or o['cat'] <= 1)}
    data, cached = None, None
    if os.path.exists(CACHE):
        try: cached = json.load(open(CACHE, encoding='utf-8'))   # {"t": время скачивания, "d": {...}}
        except Exception: cached = None
    if cached and time.time() - cached.get('t', 0) < CACHE_DAYS * 86400 and '--force' not in sys.argv:
        data = cached['d']; print(f'Википедия: беру кэш ({len(data)} объектов)')
    else:
        try:
            data = fetch(norads)
            json.dump(dict(t=time.time(), d=data), open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception as e:
            print(f'Википедия: не получилось ({e})')
            if cached: data = cached.get('d'); print('  беру старый кэш')
    if not data: return
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT): os.remove(os.path.join(OUT, fn))
    shards = {}
    for n, v in data.items():
        if int(n) in norads: shards.setdefault(int(n) // SHARD, {})[n] = v
    for k, v in shards.items():
        json.dump(v, open(os.path.join(OUT, f'{k}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump(dict(shard=SHARD, files=sorted(shards), n=sum(len(v) for v in shards.values()), lic='CC BY-SA 4.0'),
              open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8'))
    print(f'Википедия: описаний {sum(len(v) for v in shards.values())}, файлов {len(shards)}')


if __name__ == '__main__':
    main()
