import json,sys
p=r'D:\Document\tempPrj\74Series-CNN\Simulation3\current_compat_intended.json'
m=json.load(open(p,encoding='utf-8'))
# model structure inspect
print(m.keys())
pins=m['pins']; comps=m['components']
net2mem={}
for k,n in pins.items():
    net2mem.setdefault(n,[]).append(tuple(k.split('|',1)[-1].rsplit('.',1)))
# pins keys maybe board|ref.pin
cnt=0; examples=[]
for k,n in pins.items():
    rp=k.split('|',1)[-1]; ref=rp.rsplit('.',1)[0]; pin=rp.rsplit('.',1)[1]
    if not (ref.split('__')[-1].startswith('R') and pin in ('1','2')): continue
    # find other net of same resistor
    nets=[nn for kk,nn in pins.items() if kk.split('|',1)[0]==k.split('|',1)[0] and kk.split('|',1)[-1].rsplit('.',1)[0]==ref]
    for other in nets:
        if other==n: continue
        mem=net2mem.get(other,[])
        if len(mem)==2 and any(m[0].split('__')[-1].startswith('Q') and m[1]=='1' for m in mem):
            cnt+=1
            if len(examples)<10: examples.append((k,n,other,mem))
            break
print('rbase-like',cnt)
for e in examples: print(e)
