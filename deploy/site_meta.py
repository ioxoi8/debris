#!/usr/bin/env python3
"""Вписать в опубликованную копию сайта её настоящий адрес (нужен для превью ссылок и поисковиков).

  python deploy/site_meta.py <папка сайта> <адрес>     например: python deploy/site_meta.py _site https://user.github.io/debris

* index.html: метка <!--OG_IMAGE--> -> og:image, og:url и canonical (превью в Telegram/VK требует полный адрес картинки);
* robots.txt со ссылкой на sitemap.xml (если sitemap.xml есть — его делает tools/build_pages.py);
* в sitemap.xml и страницах объектов заменяется заглушка __BASE__ на адрес.
"""
import os, sys


def main():
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    web, base = sys.argv[1], sys.argv[2].rstrip('/')
    if not base.startswith('http'): raise SystemExit('адрес должен начинаться с http(s)://')
    idx = os.path.join(web, 'index.html')
    s = open(idx, encoding='utf-8').read()
    tag = (f'<meta property="og:image" content="{base}/preview.jpg">\n<meta property="og:image:width" content="1200">'
           f'<meta property="og:image:height" content="630">\n<meta property="og:url" content="{base}/">\n<link rel="canonical" href="{base}/">')
    if '<!--OG_IMAGE-->' in s:
        s = s.replace('<!--OG_IMAGE-->', tag, 1)
        open(idx, 'w', encoding='utf-8').write(s)
    n = 0
    for dp, _, fns in os.walk(web):
        for fn in fns:
            if fn.endswith(('.html', '.xml')) and fn != 'index.html' or (fn == 'index.html' and dp != web):
                p = os.path.join(dp, fn)
                t = open(p, encoding='utf-8').read()
                if '__BASE__' in t:
                    open(p, 'w', encoding='utf-8').write(t.replace('__BASE__', base)); n += 1
    robots = 'User-agent: *\nAllow: /\n'
    if os.path.exists(os.path.join(web, 'sitemap.xml')): robots += f'Sitemap: {base}/sitemap.xml\n'
    open(os.path.join(web, 'robots.txt'), 'w', encoding='utf-8').write(robots)
    print(f'адрес {base}: index.html, robots.txt, файлов с __BASE__: {n}')


if __name__ == '__main__':
    main()
