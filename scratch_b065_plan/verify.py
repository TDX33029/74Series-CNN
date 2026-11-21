#!/usr/bin/env python3
import json,re,collections,math
BASE='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
SIM='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/sim_dump.json'
LAY='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/layout.json'
b=json.load(open(BASE,encoding='utf-8'));s=json.load(open(SIM,encoding='utf-8'))
lay=json.load(open(LAY,encoding='utf-8'))
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else None
B={c['des']:c for c in b['comps']};S={c['des']:c for c in s['comps']}

# 固定对象核对
print('=== 固定对象 0 变动核对 (board vs sim_dump) ===')
fixed=[c for c in b['comps'] if not c['des'].startswith('U')]
bad=0
for c in fixed:
    d=c['des'];sc=S[d]
    for k in ('x','y','rot','layer'):
        if c[k]!=sc[k]:print('  DIFF',d,k,c[k],sc[k]);bad+=1
    # net/pad 对比
    for p,q in zip(c['pins'],sc['pins']):
        if p.get('net')!=q.get('net') or abs(p['x']-q['x'])>0.01 or abs(p['y']-q['y'])>0.01:
            print('  PIN DIFF',d,p.get('n'));bad+=1;break
print('  固定对象数=%d 差异=%d -> %s'%(len(fixed),bad,'PASS 零变动' if bad==0 else 'FAIL'))
# 板框
print('  outline board:',b['outline'],'sim:',s['outline'],'->', 'PASS' if b['outline']==s['outline'] else 'FAIL')

# layout.json 仅含U
nonu=[d for d in lay if not d.startswith('U')]
print('  layout 非U条目:',nonu,'->','PASS' if not nonu else 'FAIL')
print('  U总数=%d layout改动=%d 未改U=%s'%(len([c for c in b['comps'] if c['des'].startswith('U')]),len(lay),
      sorted(set(c['des'] for c in b['comps'] if c['des'].startswith('U'))-set(lay))))

# 每列相邻本体间隙(按x分组, 竖列 rot%180==90)
print('\n=== 每列相邻 U 本体间隙 (新值, 竖列) ===')
Us=[c for c in s['comps'] if c['des'].startswith('U') and abs(c['rot'])%180==90]
g=collections.defaultdict(list)
for c in Us:g[round(c['x'])].append(c)
allgaps=[]
for x in sorted(g):
    items=sorted(g[x],key=lambda c:c['y'])
    if len(items)<2:continue
    print('  列 x≈%d (%d片):'%(x,len(items)))
    for i in range(len(items)-1):
        a,bb=items[i],items[i+1]
        La,Lb=fpL(a['fp']),fpL(bb['fp'])
        gap=abs(a['y']-bb['y'])-(La+Lb)/2
        allgaps.append(gap)
        print('    %s(y=%.1f) <-> %s(y=%.1f): La=%.1f Lb=%.1f 本体间隙=%.2f mil'%(a['des'],a['y'],bb['des'],bb['y'],La,Lb,gap))
print('  列内相邻间隙范围: min=%.2f max=%.2f mil, 零紧贴(<0.1)数量=%d'%(min(allgaps),max(allgaps),sum(1 for x in allgaps if x<0.1)))

# 水平列间隙
print('\n=== 底部水平 U 本体间隙 (新值) ===')
Hz=[c for c in s['comps'] if c['des'].startswith('U') and abs(c['rot'])%180==0]
g2=collections.defaultdict(list)
for c in Hz:g2[round(c['x'])].append(c)
for x in sorted(g2):
    items=sorted(g2[x],key=lambda c:c['y'])
    for i in range(len(items)-1):
        a,bb=items[i],items[i+1]
        La,Lb=fpL(a['fp']),fpL(bb['fp'])
        print('    %s <-> %s: %.2f mil'%(a['des'],bb['des'],abs(a['y']-bb['y'])-(La+Lb)/2))

# 异层: U 是否进入背面SMD带 x[3400,3845] 且 y落带内
print('\n=== 异层检查 (U 不得进入背面SMD带 x[3400,3845]) ===')
inv=[c['des'] for c in s['comps'] if c['des'].startswith('U') and c['x']>3400-200]
print('  x>3200 的U:',inv,'->','PASS' if not inv else 'CHECK')
