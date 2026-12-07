import sys,glob,os
from PIL import Image
# usage: stitch.py out cols outW quality mode id1 id2 ...  (ids = random suffix of blob file names, row-major)
out,cols,outw,q,mode=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]
ids=sys.argv[6:]
fs=glob.glob('/tmp/claude-tool-results/*/*.png')
def find(i):
    m=[f for f in fs if f'-{i}-' in os.path.basename(f)]
    assert len(m)==1,(i,m); return m[0]
tiles=[Image.open(find(i)).convert('RGB') for i in ids]
tp=tiles[0].size[0]; rows=len(tiles)//cols
img=Image.new('RGB',(cols*tp,rows*tp))
for k,t in enumerate(tiles): img.paste(t,((k%cols)*tp,(k//cols)*tp))
img=img.resize((outw,outw//2),Image.LANCZOS)
if mode=='L': img=img.convert('L')
img.save(out,quality=q,optimize=True,progressive=True)
print(out,img.size,os.path.getsize(out))
