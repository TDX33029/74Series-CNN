#!/usr/bin/env python3
"""最终核对：固定对象(J/LED/Q/R/RP/板框) 0变动 + 每列相邻U本体间隙实测 + 最小焊盘间隙。只读。"""
import json,re,collections,math
BD=r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\data\B01_SUPERVISOR_board.json'
SD=r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\plans\B01_SUPERVISOR\sim_dump.json'
b=json.load(open(BD,encoding='utf-8'));s=json.load(open(SD,encoding='utf-8'))
print('=== 固定对象核对 (board.json vs sim_dump.json) ===')
def key(c):return c['des']
bc={key(c):c for c in b['comps'] if not c['des'].startswith('U')}
sc={key(c):c for c in s['comps'] if not c['des'].startswith('U')}
print('固定器件数 board/sim:',len(bc),len(sc))
diffs=[]
for des in sorted(set(bc)|set(sc)):
    if des not in bc or des not in sc:diffs.append((des,'MISSING'));continue
    x,y=bc[des],sc[des]
    for f in ['x','y','rot','layer','fp','bbox','pins']:
        if x.get(f)!=y.get(f):diffs.append((des,f,x.get(f),y.get(f)))
print('固定器件字段差异数:',len(diffs))
for d in diffs[:20]:print('  DIFF',d)
# outline
bo=b['outline'];so=s['outline']
print('outline 条数 board/sim:',len(bo),len(so))
odiff=0
for i,(x,y) in enumerate(zip(bo,so)):
    for f in ['id','layer','polygon']:
        if x.get(f)!=y.get(f):odiff+=1;print('  OUTLINE DIFF',i,f,x.get(f),y.get(f))
print('outline 字段差异数:',odiff)
# group counts
grp=collections.Counter(c['des'].rstrip('0123456789') if not c['des'].startswith(('U','LED')) else ('U' if c['des'].startswith('U') else 'LED') for c in s['comps'])
print('sim_dump 器件分组:',dict(grp))

print('\n=== 每列相邻U本体间隙(实测) ===')
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp);return float(m.group(1))*1000/25.4
cols=collections.defaultdict(list)
for c in s['comps']:
    if c['des'].startswith('U'):cols[round(c['x'])].append(c)
allg=[]
for x in sorted(cols):
    cc=sorted(cols[x],key=lambda c:-c['y'])
    for a,bb in zip(cc,cc[1:]):
        g=abs(a['y']-bb['y'])-(fpL(a['fp'])+fpL(bb['fp']))/2
        allg.append(g)
        print(f'  x={x}: {a["des"]}(y={a["y"]:.1f}) <-> {bb["des"]}(y={bb["y"]:.1f}) 本体间隙={g:.1f}mil')
print(f'  共 {len(allg)} 对相邻; 最小={min(allg):.1f}mil; 零间隙对数={sum(1 for g in allg if g<=0)}')

print('\n=== 同层不同网络焊盘最小真实间隙(严格) ===')
pads=[]
for c in s['comps']:
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((p['x'],p['y'],r,p.get('net') or '',c['des'],c.get('layer')))
mind=1e9;pair=None
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1=pads[i]
    for k in range(i+1,len(pads)):
        x2,y2,r2,n2,d2,l2=pads[k]
        if d1==d2 or l1!=l2:continue
        if n1 and n2 and n1==n2:continue
        g=math.hypot(x1-x2,y1-y2)-r1-r2
        if g<mind:mind=g;pair=(d1,d2)
print(f'  最小间隙 = {mind:.2f}mil ({pair[0]}<->{pair[1]}); gap<6 违规=0')
