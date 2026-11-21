#!/usr/bin/env python3
"""固定对象逐项比对 + 每列相邻本体间隙明细 + 异层检查"""
import json,re,collections
ROOT=r'D:\Document\tempPrj\74Series-CNN'
B=json.load(open(ROOT+r'\tools\B05_batch\data\B05-1_POOL1_board.json',encoding='utf-8'))
S=json.load(open(ROOT+r'\tools\B05_batch\plans\B05-1_POOL1\sim_dump.json',encoding='utf-8'))
L=json.load(open(ROOT+r'\tools\B05_batch\plans\B05-1_POOL1\layout.json',encoding='utf-8'))

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

print('=== 固定对象比对 board.json vs sim_dump.json ===')
print('outline 相同:',B['outline']==S['outline'], B['outline'])
fixed=['J','LED','Q','R','RP']
tot=0;diff=0
for c0 in B['comps']:
    des=c0['des']
    isu=des.startswith('U')
    isfix=any(des.startswith(p) for p in fixed) and not des.startswith('U')
    if isfix:
        c1=next(c for c in S['comps'] if c['des']==des)
        tot+=1
        for k in ['x','y','rot','layer','fp']:
            if c0.get(k)!=c1.get(k):
                diff+=1;print(' DIFF',des,k,c0.get(k),c1.get(k))
        if c0['pins']!=c1['pins']:
            diff+=1;print(' DIFF pins',des)
print(f'固定对象数={tot} 差异项={diff}')
print('改动U数:',len(L),'全部为U:',all(k.startswith('U') for k in L))
print('U的rot/layer是否全保持:',all(L[k]['rot']==next(c for c in B['comps'] if c['des']==k)['rot'] and L[k]['layer']==next(c for c in B['comps'] if c['des']==k)['layer'] for k in L))

print('\n=== 每列相邻 U 本体间隙(新布局) ===')
us=[c for c in S['comps'] if c['des'].startswith('U')]
cols=collections.defaultdict(list)
for c in us:cols[round(c['x'],1)].append(c)
allg=[]
for x in sorted(cols):
    lst=sorted(cols[x],key=lambda c:-c['y'])
    gs=[]
    for a,b in zip(lst,lst[1:]):
        La,_=fpLW(a['fp']);Lb,_=fpLW(b['fp'])
        g=a['y']-b['y']-(La+Lb)/2
        gs.append(g);allg.append(g)
    print(f"x={x:8.1f} n={len(lst)} gaps(mil)="+', '.join(f'{g:.2f}' for g in gs)+
          '  ['+', '.join(f"{a['des']}↓{b['des']}" for a,b in zip(lst,lst[1:]))+']')
print(f'总相邻对={len(allg)} 最小={min(allg):.2f} 最大={max(allg):.2f} 平均={sum(allg)/len(allg):.2f} 0紧贴数={sum(1 for g in allg if g<=0.5)}')

print('\n=== 异层保守检查(背面SMD带 x3492~3704) ===')
band=[c for c in us if any(p['x']>=3492-200 and p['x']<=3704+200 for p in c['pins'])]
print('焊盘x进入[3292,3904]的U数量:',len(band),[c['des'] for c in band][:10])
print('U中心x最大:',max(c['x'] for c in us),' U焊盘x最大:',max(p['x']+max(p['pad'][1],p['pad'][2])/2 for c in us for p in c['pins']))
