#!/usr/bin/env python3
"""Local-search column assignment minimizing x span."""
import json,random,math,sys,re
b=json.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def padhw(pp):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=abs(pp.get('rot',pp.get('rotation',0)) or 0)%180
    return (h/2,w/2) if prot==90 else (w/2,h/2)
info={}
for c in b['comps']:
    if not c['des'].startswith('U'):continue
    E=max(abs(-(pp['y']-c['y']))+padhw({'pad':pp['pad'],'rot':(pp.get('rot',0)+90)%180})[0] for pp in c['pins'])
    ey=max(abs(pp['x']-c['x'])+padhw({'pad':pp['pad'],'rot':(pp.get('rot',0)+90)%180})[1] for pp in c['pins'])
    L,W=fpLW(c['fp'])
    info[c['des']]=(E,ey,L/2)
D=list(info);Y0,Y1=-3216.2,-11.8
def fits(col):
    if len(col)>4:return False
    seps=[max(info[col[i]][1]+info[col[i+1]][1]+8,info[col[i]][2]+info[col[i+1]][2]+1) for i in range(len(col)-1)]
    cap=(Y1-info[col[0]][1])-(Y0+info[col[-1]][1])
    return sum(seps)<=cap
def span(cols,marg):
    E=[max(info[d][0] for d in c) for c in cols]
    return E[0]+E[-1]+2*sum(E[1:-1])+8*marg
sizes=[3,4,3,4,3,4,3,4,3]
marg=6.0
random.seed(9)
best=None;bv=1e9
for restart in range(400):
    cols=[[] for _ in range(9)];cap=list(sizes);od=list(D);random.shuffle(od)
    if restart==0:
        seed=[['U9010','U9133','U9017'],['U9143','U9145','U9008','U9013'],['U9142','U9004','U9009'],['U9114','U9026','U9034','U9022'],['U9035','U9084','U9011'],['U9109','U9006','U9036','U9113'],['U9021','U9018','U9025'],['U9029','U9132','U9030','U9007'],['U9033','U9001','U9110']]
        cols=[list(c) for c in seed];cap=[0]*9
    else:
        for d in od:
            ch=[i for i in range(9) if cap[i]>0]
            i=random.choice(ch);cols[i].append(d);cap[i]-=1
    if not all(fits(c) for c in cols):continue
    cur=span(cols,marg)
    # local search: swap chips between columns
    for it in range(6000):
        i,j=random.sample(range(9),2)
        if not cols[i] or not cols[j]:continue
        ai=random.randrange(len(cols[i]));aj=random.randrange(len(cols[j]))
        cols[i][ai],cols[j][aj]=cols[j][aj],cols[i][ai]
        if not fits(cols[i]) or not fits(cols[j]):
            cols[i][ai],cols[j][aj]=cols[j][aj],cols[i][ai];continue
        v=span(cols,marg)
        if v<=cur:cur=v
        else:
            cols[i][ai],cols[j][aj]=cols[j][aj],cols[i][ai]
    if cur<bv:bv=cur;best=[list(c) for c in cols]
print('best span margin6:',bv)
for i,c in enumerate(best):
    print(' col%d Emax=%.2f'%(i,max(info[d][0] for d in c)),c)
