import json,re,collections
b=json.load(open('tools/B08_batch/data/B08-5_FC1_board.json',encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
us=[c for c in b['comps'] if c['des'].startswith('U')]
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 0
def fpW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(2))*1000/25.4 if m else 0
rows=[]
for c in us:
    d=c['des']
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else None
    L=fpL(c['fp']);W=fpW(c['fp'])
    rows.append((d,L,W,ideal,len(jn),c['fp']))
rows.sort(key=lambda r:(r[3] if r[3] is not None else -9999))
print('%-8s %7s %7s %9s %4s %s'%('des','L(mil)','W(mil)','idealY','jNets','fp'))
for d,L,W,ideal,n,fp in rows:
    print('%-8s %7.1f %7.1f %9.1f %4d %s'%(d,L,W,ideal if ideal else -9999,n,fp))
print('\nTotal body len:',sum(r[1] for r in rows))
vals=[r[3] for r in rows if r[3] is not None]
print('idealY range:',min(vals),max(vals))
# U-U shared nets (strong connections)
unets={c['des']:set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP) for c in us}
pairs=[]
for i in range(len(us)):
    for k in range(i+1,len(us)):
        a,b=us[i]['des'],us[k]['des']
        sh=unets[a]&unets[b]
        if sh: pairs.append((len(sh),a,b,sorted(sh)))
pairs.sort(reverse=True)
print('\nTop U-U shared-net pairs count:',len(pairs))
for x in pairs[:25]: print('  ',x[0],x[1],x[2],x[3][:4])
