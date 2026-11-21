#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做 solve6: 全芯片退火(x/y/rot自由) — 借鉴B06-4同款方法。
从v1布局出发, 网格加速评估 strict_check_all 全部判据, 退火至 hard=0 且 TH-SMD最小间隙>=25。
纯离线。
"""
import json,re,math,random,collections,time,sys
ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
V1=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout_v1_failed.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG=ROOT+'/scratch_b063_redo2/solve6_debug.json'
b=json.load(open(BOARD,encoding='utf-8'))
v1=json.load(open(V1,encoding='utf-8'))
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
comps={c['des']:c for c in b['comps'] if c.get('des')}
UD=sorted(v1.keys())
U={}
for d in UD:
    c=comps[d];L,W=fpLW(c['fp']);pads=[]
    for p in c['pins']:
        pa=p.get('pad') or [0,63,63];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((p['x']-c['x'],p['y']-c['y'],r,p.get('net') or ''))
    U[d]={'L':L,'W':W,'pads':pads,'orot':c.get('rot',0)}
FIX=[];SMD=[]
for c in b['comps']:
    if c['des'].startswith('U'):continue
    for p in c.get('pins',[]):
        pa=p.get('pad') or [0,63,63];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        t=(float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer'))
        FIX.append(t)
        if c.get('layer')==2 and c['des'].startswith(('Q','R')):SMD.append(t)
X0,Y0,X1,Y1=0.0,-3228.3465,3937.0079,0.0
EDGE=11.8;CLEAR=6.0;CELL=120.0
SMDG=collections.defaultdict(list)
for p in SMD:SMDG[(int(p[0]//CELL),int(p[1]//CELL))].append(p)
SMDNEAR={}
for cx in range(-1,34):
    for cy in range(-28,1):
        acc=[]
        for dx in (-1,0,1):
            for dy in (-1,0,1):acc+=SMDG.get((cx+dx,cy+dy),())
        SMDNEAR[(cx,cy)]=acc
def rotpt(dx,dy,deg):
    t=math.radians(deg);return(dx*math.cos(t)+dy*math.sin(t),-dx*math.sin(t)+dy*math.cos(t))
def chip_pads(d,x,y,rot):
    u=U[d];delta=rot-u['orot'];out=[]
    for ox,oy,r,n in u['pads']:
        rx,ry=rotpt(ox,oy,delta);out.append((x+rx,y+ry,r,n,d,1))
    return out
def chip_body(d,x,y,rot):
    u=U[d];L,W=u['L'],u['W'];w,h=(W,L) if abs(rot)%180==90 else (L,W)
    return(x-w/2,y-h/2,x+w/2,y+h/2)
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=[c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED')][0]
ny=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:ny[p['net']].append(float(p['y']))
ny={n:sum(v)/len(v) for n,v in ny.items()}
IDEAL={}
for d in UD:
    jn=set(p['net'] for p in comps[d]['pins'] if p['net'] in ny)
    IDEAL[d]=sum(ny[n] for n in jn)/len(jn) if jn else None

def evaluate(pos):
    pads=[];bodies=[]
    for d in pos:
        x,y,rot=pos[d];pads+=chip_pads(d,x,y,rot);bodies.append(chip_body(d,x,y,rot))
    allpads=pads+FIX
    grid=collections.defaultdict(list)
    for p in allpads:grid[(p[5],int(p[0]//CELL),int(p[1]//CELL))].append(p)
    v=0
    for p in allpads:
        ax,ay,ar,an,ad,al=p;cx,cy=int(ax//CELL),int(ay//CELL)
        for ddx in (-1,0,1):
            for ddy in (-1,0,1):
                for q in grid.get((al,cx+ddx,cy+ddy),()):
                    bx,by,br,bn,bd,bl=q
                    if bd<=ad:continue
                    if ad==bd or al!=bl:continue
                    if an and bn and an==bn:continue
                    if (ax-bx)**2+(ay-by)**2 < (ar+br+CLEAR)**2:v+=1
    ob=0
    for x,y,r,net,d,l in allpads:
        if d.startswith('J'):continue
        if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE:ob+=1
    bo=0
    for i in range(len(bodies)):
        a=bodies[i]
        for k in range(i+1,len(bodies)):
            bb=bodies[k]
            ox=min(a[2],bb[2])-max(a[0],bb[0]);oy=min(a[3],bb[3])-max(a[1],bb[1])
            if ox>0 and oy>0 and ox*oy>4:bo+=1
    mn=1e9;over=0
    for p in pads:
        if not p[4].startswith('U'):continue
        ax,ay,ar,an=p[0],p[1],p[2],p[3];cx,cy=int(ax//CELL),int(ay//CELL)
        for sb in SMDNEAR.get((cx,cy),()):
            if an and sb[3] and an==sb[3]:continue
            g=math.hypot(ax-sb[0],ay-sb[1])-ar-sb[2]
            if g<mn:mn=g
            if g<0:over+=1
    hard=v+ob+bo+over
    # 同列本体间隙(软): 按x相近聚类, 仅rot相同列
    cols=collections.defaultdict(list)
    for i,d in enumerate(pos):
        col=round(pos[d][0]/60)*60
        cols[col].append(bodies[i])
    ming=1e9
    for arr in cols.values():
        arr.sort(key=lambda a:-a[3])
        for i in range(len(arr)-1):
            g=arr[i][1]-arr[i+1][3]
            if g<ming:ming=g
    dev=sum(abs(pos[d][1]-IDEAL[d]) for d in pos if IDEAL.get(d) is not None)
    score=10000*hard+max(0,25.0-mn)*8.0+max(0,8.0-ming)*20.0+dev*0.01
    st={'gap':v,'edge':ob,'body':bo,'thsmd_over':over,'thsmd_min':round(mn,1),
        'min_body_gap':round(ming,1) if ming<1e8 else None,'pin_dev':round(dev),'hard':hard}
    return score,st

def pos_from(layout):
    return {d:(v['x'],v['y'],v['rot']) for d,v in layout.items()}

def anneal(seed,iters,start,T0=45.0,T1=0.2):
    rnd=random.Random(seed)
    cur=dict(start);cs,ct=evaluate(cur)
    best=dict(cur);bs,bt=cs,ct
    t0=time.time()
    for it in range(iters):
        T=max(T1,T0*(1.0-it/iters))
        d=rnd.choice(UD);x,y,rot=cur[d]
        mv=rnd.random()
        if mv<0.30:x+=rnd.gauss(0,18)
        elif mv<0.60:y+=rnd.gauss(0,18)
        elif mv<0.72:rot=0 if rot==90 else 90
        elif mv<0.86:x+=rnd.gauss(0,70)
        else:y+=rnd.gauss(0,70)
        u=U[d];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
        # 允许 rot=0 到 x~3100 (TH-SMD罚分处理), 但本体不得越板/碰J
        if x-w/2<205 or x+w/2>3400 or y-h/2>=-12 or y+h/2<=-3215:continue
        trial=dict(cur);trial[d]=(round(x,1),round(y,1),rot)
        ts,tt=evaluate(trial)
        delta=ts-cs
        acc=True if delta<=0 else (rnd.random()<math.exp(max(-700.0,-delta/max(T,1e-6))))
        if acc:
            cur,cs=trial,ts
            if ts<bs:best,bs,bt=dict(trial),ts,tt
        if it%10000==0:
            print(f'seed{seed} it{it} T{T:.1f} cur={cs:.0f} best={bs:.0f} {bt} t={time.time()-t0:.0f}s',flush=True)
    return bs,bt,best

def main():
    start=pos_from(v1)
    s0,st0=evaluate(start);print('v1 start',st0,'score',round(s0),flush=True)
    overall=None
    for seed in [101,202,303,404,505]:
        bs,bt,best=anneal(seed,30000,start)
        print('SEED',seed,'FINAL',bt,'score',round(bs),flush=True)
        if overall is None or bs<overall[0]:overall=(bs,bt,best)
        if bt['hard']==0 and bt['thsmd_min']>=25:break
    bs,bt,best=overall
    print('OVERALL',bt)
    lay={d:{'x':best[d][0],'y':best[d][1],'rot':best[d][2],'layer':1} for d in sorted(best)}
    json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'score':bs,'st':bt,'pos':{d:list(best[d]) for d in sorted(best)}},open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)
if __name__=='__main__':main()
