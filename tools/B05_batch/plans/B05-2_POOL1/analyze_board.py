import json, re, collections, math, sys

BOARD='tools/B05_batch/data/B05-2_POOL1_board.json'
d=json.load(open(BOARD,encoding='utf-8'))
comps=d['comps']

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def pre(des):
    if des.startswith('U'): return 'U'
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('J'): return 'J'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    return 'OTHER'

cnt=collections.Counter(pre(c['des']) for c in comps)
print('COUNTS',dict(cnt),'TOTAL',len(comps))
print('OUTLINE',d['outline'])

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
jlist=[c for c in comps if pre(c['des'])=='J']
print('J count',len(jlist))
for c in jlist:
    print('J',c['des'],'x',c['x'],'y',c['y'],'layer',c.get('layer'),'pins',len(c['pins']))
    for p in c['pins']:
        print('   Jpin',p['n'],'x',p['x'],'y',round(p['y'],1),'net',p['net'])

net_y=collections.defaultdict(list)
if jlist:
    for p in jlist[0]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
print('J signal nets',len(net_y))

us=[c for c in comps if pre(c['des'])=='U']
print('--- U details (des x y rot layer fp L W halfY nPins nJnet idealY dev) ---')
for c in sorted(us,key=lambda c:(c['x'],-c['y'])):
    L,W=fpLW(c['fp'])
    rot=abs(c.get('rot',0))%180
    halfY=(L/2 if rot==90 else W/2)
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in jn)/len(jn) if jn else None
    dev=abs(c['y']-ideal) if ideal is not None else None
    print('U',c['des'],'x',c['x'],'y',c['y'],'rot',c.get('rot'),'lay',c.get('layer'),
          'fp',c['fp'],'L',round(L,1) if L else None,'W',round(W,1) if W else None,
          'halfY',round(halfY,1),'nP',len(c['pins']),'nJ',len(jn),
          'ideal',round(ideal,1) if ideal is not None else None,
          'dev',round(dev,1) if dev is not None else None)

# columns by x (tolerance 6 mil)
cols=collections.defaultdict(list)
for c in us:
    key=round(c['x']/6)*6
    cols[key].append(c)
print('--- columns by x ---')
for xkey in sorted(cols):
    arr=sorted(cols[xkey],key=lambda c:-c['y'])
    print('COL x~',xkey,'n',len(arr))
    for k,c in enumerate(arr):
        L,W=fpLW(c['fp']);rot=abs(c.get('rot',0))%180;halfY=(L/2 if rot==90 else W/2)
        gap=None
        if k+1<len(arr):
            cn=arr[k+1];Ln,Wn=fpLW(cn['fp']);rot2=abs(cn.get('rot',0))%180;halfYn=(Ln/2 if rot2==90 else Wn/2)
            gap=round((c['y']-cn['y'])-(halfY+halfYn),2)
        print('   ',c['des'],'y',c['y'],'halfY',round(halfY,1),'gap_to_next',gap)

# fixed summary
print('--- fixed objects ranges ---')
for typ in ['LED','Q','R','RP']:
    arr=[c for c in comps if pre(c['des'])==typ]
    if not arr: continue
    print(typ,'n',len(arr),'x[',min(c['x'] for c in arr),',',max(c['x'] for c in arr),'] y[',min(c['y'] for c in arr),',',max(c['y'] for c in arr),'] layers',sorted(set(c.get('layer') for c in arr)))
    if typ in ('Q','R','RP'):
        band=[c for c in arr if c.get('layer')==2 and 3492<=c['x']<=3704]
        if band:
            print('   back-band(layer2,x3492-3704) n',len(band),'y[',min(c['y'] for c in band),',',max(c['y'] for c in band),']')

# U layers
print('U layers',sorted(set(c.get('layer') for c in us)))
print('U rots',sorted(set(c.get('rot') for c in us)))
