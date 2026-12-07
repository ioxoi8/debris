import re,json,os
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
s=open(os.path.join(ROOT,'src','index.html'),encoding='utf-8').read()
i=s.index("'use strict';");js=s[i:]
js=re.sub(r'/\*[\s\S]*?\*/','',js)
js=re.sub(r'(?<![:\'"\\/])//[^\n]*','',js)
d=json.load(open(os.path.join(ROOT,'site','data','en.json'),encoding='utf-8'))
CY=re.compile('[А-Яа-яЁё]')
found=[]
def add(x):
    for part in re.split(r'<[^>]*>|\$\{|\}',x):
        part=part.strip()
        if '>' in part: part=part.split('>')[-1].strip()
        if CY.search(part) and not any(c in part for c in '"<=`') and part not in d and part not in found: found.append(part)
for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'",js): add(m.group(1))
for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"',js): add(m.group(1))
for m in re.finditer(r'`([^`]*)`',js): add(m.group(1))
SKIP=lambda x:len(x)<40 and x==x.lower() and ' ' not in x  # поисковые синонимы и т. п.
CITY=set(re.findall(r"'([^']+)':'[A-Z]",s[s.index('const CITY_EN'):s.index('function translitRu')]))
found=[x for x in found if x not in CITY and not SKIP(x) and '|' not in x and '?' not in x and '||' not in x]
print('нет в en.json:',len(found))
for x in found:print(' ',x)
