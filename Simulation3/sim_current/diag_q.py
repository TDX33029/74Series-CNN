import json
m=json.load(open(r'D:\Document\tempPrj\74Series-CNN\Simulation3\current_compat_intended.json',encoding='utf-8'))
pins=m['pins']; comps=m['comps']
qrefs=[r for r,c in comps.items() if c.get('parttype','').upper().startswith('S8050')]
print('q count',len(qrefs))
# build per ref pins
from collections import defaultdict
rp=defaultdict(dict)
for k,n in pins.items():
    b,rp0=k.split('|',1); ref,pin=rp0.rsplit('.',1); rp[ref][pin]=n
nonled=[]
for r in qrefs:
    c=rp.get(r,{})
    coll=c.get('3')
    if coll and not str(coll).split('::')[-1].upper().startswith('LED'):
        nonled.append((r,coll,c))
print('nonled collectors',len(nonled))
for x in nonled[:20]: print(x)
