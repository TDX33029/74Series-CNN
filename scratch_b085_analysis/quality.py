import json,math,re,collections
b=json.load(open('tools/B08_batch/data/B08-5_FC1_board.json',encoding='utf-8'))
lay=json.load(open('tools/B08_batch/plans/B08-5_FC1/layout.json',encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else None
# column gaps
col=collections.defaultdict(list)
for d,v in lay.items():
    if d.startswith('U'): col[v['x']].append((d,v['y'],fpL(cs[d]['fp'])))
print('=== U 列内相邻本体间隙 ===')
gaps=[]
for x in sorted(col):
    items=sorted(col[x],key=lambda t:-t[1])
    gs=[]
    for i in range(len(items)-1):
        g=items[i][1]-items[i][2]/2-items[i+1][1]-items[i+1][2]/2
        gs.append(g); gaps.append(g)
    print('x=%-7.1f n=%d gaps=%s'%(x,len(items),', '.join('%.2f'%g for g in gs)))
print('min gap=%.2f max=%.2f zero-touch=%d'%(min(gaps),max(gaps),sum(1 for g in gaps if g<=0.5)))
# same-layer pad min gap (all comps)
dump=json.load(open('tools/B08_batch/plans/B08-5_FC1/sim_dump.json',encoding='utf-8'))
pads=[]
for c in dump['comps']:
    for p in c.get('pins',[]):
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer')))
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
vg=[]
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1=pads[i]
    for j in range(i+1,len(pads)):
        x2,y2,r2,n2,d2,l2=pads[j]
        if d1==d2 or l1!=l2:continue
        if n1 and n2 and n1==n2:continue
        g=math.hypot(x1-x2,y1-y2)-r1-r2
        vg.append((g,d1,d2))
vg.sort()
print('\n=== 同层最小焊盘间隙(全部器件,排除同网) ===')
for g,a,c in vg[:12]: print('  %.2f %s<->%s'%(g,a,c))
print('U-U min: %.2f'%min(g for g,a,c in vg if a.startswith('U') and c.startswith('U')))
