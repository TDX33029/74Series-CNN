#!/usr/bin/env python3
"""固定对象 0 变动核对 + 每列相邻 U 本体间隙统计（基于 sim_dump 实测坐标）。"""
import json,re,collections
B='tools/B05_batch/data/B05-2_POOL1_board.json'
S='tools/B05_batch/plans/B05-2_POOL1/sim_dump.json'
b=json.load(open(B,encoding='utf-8'));s=json.load(open(S,encoding='utf-8'))
bc={c['des']:c for c in b['comps']};sc={c['des']:c for c in s['comps']}

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

# 1 outline
print('=== OUTLINE ===')
print('board ',b['outline'])
print('simdump',s['outline'])
print('outline identical:',b['outline']==s['outline'])

# 2 fixed objects full-field compare
def typ(des):
    if des.startswith('U'):return 'U'
    if des.startswith('LED'):return 'LED'
    if des.startswith('RP'):return 'RP'
    if des.startswith('J'):return 'J'
    if des.startswith('Q'):return 'Q'
    if des.startswith('R'):return 'R'
    return 'OTHER'
fixed=[des for des in bc if typ(des)!='U']
bad=[]
for des in fixed:
    a=bc[des];c=sc.get(des)
    if c is None:bad.append((des,'missing'));continue
    for k in ('x','y','rot','layer','fp','bbox','pins','net'):
        if a.get(k)!=c.get(k):
            bad.append((des,k,a.get(k),c.get(k)));break
print('=== FIXED OBJECTS ===')
print('fixed count',len(fixed),'changed',len(bad))
for x in bad[:20]:print('  CHANGED',x)
print('fixed 0-change:', 'PASS' if not bad else 'FAIL')

# 3 allPads fixed portion (count)
print('allPads count board/simdump',len(b.get('allPads',[])),len(s.get('allPads',[])))

# 4 column gaps
print('=== COLUMN BODY GAPS (sim_dump actual) ===')
us=[c for c in s['comps'] if c['des'].startswith('U')]
cols=collections.defaultdict(list)
for c in us:
    key=round(c['x']/6)*6
    cols[key].append(c)
allgaps=[]
for xk in sorted(cols):
    arr=sorted(cols[xk],key=lambda c:-c['y'])
    print(f'COL x~{xk} n={len(arr)}')
    for i,c in enumerate(arr):
        L,W=fpLW(c['fp']);rot=abs(c.get('rot',0))%180;half=(L/2 if rot==90 else W/2)
        g=None
        if i+1<len(arr):
            cn=arr[i+1];Ln,Wn=fpLW(cn['fp']);r2=abs(cn.get('rot',0))%180;hn=(Ln/2 if r2==90 else Wn/2)
            g=round((c['y']-cn['y'])-(half+hn),3);allgaps.append(g)
        print(f'   {c["des"]:8s} y={c["y"]:9.2f} L={L:7.1f} half={half:7.1f} gap_to_next={g}')
print('min gap',min(allgaps) if allgaps else None,'max gap',max(allgaps) if allgaps else None)
print('all gaps >=6:', 'PASS' if allgaps and min(allgaps)>=6 else 'FAIL')
print('all gaps >0 (no touch):', 'PASS' if allgaps and min(allgaps)>0 else 'FAIL')
