#!/usr/bin/env python3
import json, re, collections, math

BOARD='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
b=json.load(open(BOARD,encoding='utf-8'))
cs=b['comps']
by={c['des']:c for c in cs}
Us=[c for c in cs if c['des'].startswith('U')]
J=[c for c in cs if c['des'].startswith('J')][0]

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

def body_along_y(c):
    rot=abs(c['rot'])%180
    return rot==90

# J pin nets -> y
jnet2y=collections.defaultdict(list)
for p in J['pins']:
    if p.get('net'):
        jnet2y[p['net']].append(p['y'])

# U header ideal y & count
print('=== U header connection / ideal y (current) ===')
uinfo={}
for c in Us:
    nets=set(p['net'] for p in c['pins'] if p.get('net'))
    jys=[]
    jcount=0
    for n in nets:
        if n in jnet2y:
            jcount+=1
            jys+=jnet2y[n]
    ideal=sum(jys)/len(jys) if jys else None
    uinfo[c['des']]={'ideal':ideal,'jcount':jcount,'nets':nets,
                     'y':c['y'],'x':c['x'],'rot':c['rot']}
    print(f"  {c['des']:6s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c['rot']:3.0f} "
          f"jcount={jcount:2d} ideal={('%8.1f'%ideal) if ideal else '   None'} "
          f"dev={('%7.1f'%abs(c['y']-ideal)) if ideal else '   -'}")

# column grouping by x (tolerance 60)
def cluster_x(items,tol=60):
    xs=sorted(items,key=lambda c:c['x'])
    groups=[]
    for c in xs:
        if groups and abs(c['x']-groups[-1][-1]['x'])<=tol:
            groups[-1].append(c)
        else:
            groups.append([c])
    return groups

print('\n=== per vertical-column adjacent body gaps (current) ===')
vert=[c for c in Us if body_along_y(c)]
for g in cluster_x(vert):
    g=sorted(g,key=lambda c:c['y'])
    cx=sum(c['x'] for c in g)/len(g)
    print(f"COLUMN x~{cx:7.1f} n={len(g)}")
    for i in range(len(g)-1):
        a,bb=g[i],g[i+1]
        La=fpLW(a['fp'])[0];Lb=fpLW(bb['fp'])[0]
        gap=abs(a['y']-bb['y'])-(La+Lb)/2
        print(f"   {a['des']:6s}({a['y']:8.1f}) <-> {bb['des']:6s}({bb['y']:8.1f}) "
              f"La={La:.1f} Lb={Lb:.1f} gap={gap:7.2f} mil")

print('\n=== bottom horizontal U (rot 0/270) ===')
for c in sorted([c for c in Us if not body_along_y(c)],key=lambda c:(c['x'],c['y'])):
    L,W=fpLW(c['fp'])
    print(f"  {c['des']:6s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c['rot']:3.0f} L={L:.1f} W={W:.1f}")

# strong connections: shared net count among U pairs
print('\n=== top U-U shared net counts (strong connections) ===')
nu=len(Us)
sh=[]
for i in range(nu):
    for j in range(i+1,nu):
        common=Us[i]['pins'] and (uinfo[Us[i]['des']]['nets'] & uinfo[Us[j]['des']]['nets'])
        n=len(common) if common else 0
        if n>=2:
            sh.append((n,Us[i]['des'],Us[j]['des']))
sh.sort(reverse=True)
for n,a,bb in sh[:40]:
    print(f"   {a:6s} <-> {bb:6s} shared={n}")
