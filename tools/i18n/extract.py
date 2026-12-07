import re,json,sys
s=open('/home/claude/work/debris_globe/src/index.html',encoding='utf-8').read()
CY=re.compile('[А-Яа-яЁё]')
out=[]
def add(x):
    x=x.strip()
    # split on html tags
    for part in re.split(r'<[^>]*>',x):
        part=part.strip()
        if CY.search(part) and part not in out: out.append(part)
# 1) html outside scripts
parts=re.split(r'(<script[\s\S]*?</script>|<style[\s\S]*?</style>)',s)
for p in parts:
    if p.startswith('<style'): continue
    if p.startswith('<script'):
        js=re.sub(r'/\*[\s\S]*?\*/','',p)
        js=re.sub(r'(?<![:\'"\\/])//[^\n]*','',js)
        # template literals: crude scan
        i=0;n=len(js)
        while i<n:
            c=js[i]
            if c in '\'"':
                j=i+1
                while j<n and js[j]!=c:
                    if js[j]=='\\': j+=1
                    if js[j]=='\n': break
                    j+=1
                add(js[i+1:j]);i=j+1;continue
            if c=='`':
                j=i+1;depth=0;buf=''
                while j<n:
                    if js[j]=='\\': buf+=js[j:j+2];j+=2;continue
                    if js[j]=='$' and j+1<n and js[j+1]=='{':
                        add(buf);buf='';d=1;j+=2
                        while j<n and d>0:
                            if js[j]=='{': d+=1
                            elif js[j]=='}': d-=1
                            elif js[j]=='`':
                                # nested template: skip to its end
                                k=j+1
                                while k<n and js[k]!='`':
                                    if js[k]=='$' and js[k+1]=='{':
                                        dd=1;k+=2
                                        while k<n and dd>0:
                                            if js[k]=='{':dd+=1
                                            elif js[k]=='}':dd-=1
                                            k+=1
                                        continue
                                    k+=1
                                # collect nested literal text
                                for seg in re.split(r'\$\{[^}]*\}',js[j+1:k]): add(seg)
                                j=k
                            j+=1
                        continue
                    if js[j]=='`': break
                    buf+=js[j];j+=1
                add(buf);i=j+1;continue
            i+=1
    else:
        for x in re.findall(r'>([^<>]*)<',p): add(x)
        for x in re.findall(r'(?:aria-label|title|placeholder|content)="([^"]*)"',p): add(x)
json.dump(out,open('/home/claude/scratch/i18n/strings.json','w'),ensure_ascii=False,indent=0)
print(len(out),sum(len(x) for x in out))
