#!/usr/bin/env python3
import json,re,collections
B='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
b=json.load(open(B,encoding='utf-8'))
by={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
j=by['J20505']
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800
print(f"{'des':8s} {'x':>7s} {'y':>8s} {'rot':>4s} {'L':>6s} {'ideal':>8s} {'dev':>7s} {'jc':>3s}")
rows=[]
for c in b['comps']:
    if not c['des'].startswith('U'):continue
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else None
    dev=abs(c['y']-ideal) if ideal else None
    L=fpL(c['fp'])
    print(f"{c['des']:8s} {c['x']:7.1f} {c['y']:8.1f} {c['rot']:4.0f} {L:6.1f} "
          f"{('%8.1f'%ideal) if ideal else '     -'} {('%7.1f'%dev) if dev else '   -'} {len(jn):3d}")
    rows.append((c['des'],c['x'],c['y'],c['rot'],L,ideal,dev,len(jn)))
print('total dev=',sum(r[6] for r in rows if r[6]))
print('all ideal range',min(r[5] for r in rows if r[5]),max(r[5] for r in rows if r[5]))
