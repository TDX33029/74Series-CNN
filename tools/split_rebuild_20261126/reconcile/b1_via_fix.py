#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 B1 的 16 个 SMD->TH 失败网补一个过孔：SMD 底部短引出 -> via -> 内层主干。"""
import json, math, argparse, heapq, time
from collections import defaultdict, Counter

STEP = 5
CLEAR = 6.0
TRACK_W = 6.0
PAD_INFLATE = 9.0
TRACK_INFLATE = 12.0
VIA_INFLATE = 18.0
BOARD_W, BOARD_H = 3937.008, 3228.3465
LAYERS = [1, 2, 15, 16, 17, 18]
LNAME = {1: 'Top', 2: 'Bottom', 15: 'Inner1', 16: 'Inner2', 17: 'Inner3', 18: 'Inner4'}
NX = int(BOARD_W // STEP) + 1
NY = int(BOARD_H // STEP) + 1
DIRS = [(1,0,STEP),(-1,0,STEP),(0,1,STEP),(0,-1,STEP),
        (1,1,STEP*math.sqrt(2)),(1,-1,STEP*math.sqrt(2)),(-1,1,STEP*math.sqrt(2)),(-1,-1,STEP*math.sqrt(2))]

def rot_pt(x,y,cx,cy,deg):
    if not deg: return x-cx,y-cy
    a=math.radians(deg); c,s=math.cos(a),math.sin(a); dx,dy=x-cx,y-cy
    return dx*c+dy*s, -dx*s+dy*c

def inside(pad,x,y,infl=0.0):
    sh=pad.get('shape') or ['ELLIPSE',pad.get('width',10),pad.get('height',10)]
    w=float(sh[1]); h=float(sh[2]); deg=float(sh[3]) if len(sh)>3 else float(pad.get('rotation',0) or 0)
    u,v=rot_pt(x,y,pad['x'],pad['y'],deg)
    if sh[0]=='RECT':
        return abs(u)<=w/2+infl and abs(v)<=h/2+infl
    rx,ry=w/2+infl,h/2+infl
    return rx>0 and ry>0 and (u*u)/(rx*rx)+(v*v)/(ry*ry)<=1.0

def raster_pad(block,pad,layers,infl):
    x,y=pad['x'],pad['y']; sh=pad.get('shape') or ['ELLIPSE',10,10]
    r=max(float(sh[1]),float(sh[2]))/2+infl
    for iy in range(max(0,int((y-r)//STEP)),min(NY-1,int((y+r)//STEP)+1)+1):
        for ix in range(max(0,int((x-r)//STEP)),min(NX-1,int((x+r)//STEP)+1)+1):
            if inside(pad,ix*STEP,iy*STEP,infl):
                for L in layers: block[L][iy,ix]=True

def raster_line(block,L,x1,y1,x2,y2,infl):
    r=infl; dx,dy=x2-x1,y2-y1; l2=dx*dx+dy*dy; b=block[L]
    for iy in range(max(0,int((min(y1,y2)-r)//STEP)),min(NY-1,int((max(y1,y2)+r)//STEP)+1)+1):
        yy=iy*STEP
        for ix in range(max(0,int((min(x1,x2)-r)//STEP)),min(NX-1,int((max(x1,x2)+r)//STEP)+1)+1):
            xx=ix*STEP
            if l2==0: d2=(xx-x1)**2+(yy-y1)**2
            else:
                t=max(0.0,min(1.0,((xx-x1)*dx+(yy-y1)*dy)/l2)); px,py=x1+t*dx,y1+t*dy
                d2=(xx-px)**2+(yy-py)**2
            if d2<=r*r: b[iy,ix]=True

def pad_allow(pad,infl):
    out=set(); x,y=pad['x'],pad['y']; sh=pad.get('shape') or ['ELLIPSE',10,10]
    r=max(float(sh[1]),float(sh[2]))/2+infl
    for iy in range(max(0,int((y-r)//STEP)),min(NY-1,int((y+r)//STEP)+1)+1):
        for ix in range(max(0,int((x-r)//STEP)),min(NX-1,int((x+r)//STEP)+1)+1):
            if inside(pad,ix*STEP,iy*STEP,infl): out.add((ix,iy))
    return out

def octile(ax,ay,bx,by):
    dx=abs(ax-bx); dy=abs(ay-by)
    return (dx+dy)+(math.sqrt(2)-2)*min(dx,dy)*STEP

def astar(L,start,goal,pad_block,track_block,allow,limit=700000):
    sx,sy=start; gx,gy=goal
    def blocked(ix,iy):
        if ix<0 or iy<0 or ix>=NX or iy>=NY: return True
        if (ix,iy) in allow: return False
        return bool(pad_block[L][iy,ix] or track_block[L][iy,ix])
    if blocked(sx,sy) or blocked(gx,gy): return None
    openh=[(octile(sx,sy,gx,gy),0.0,(sx,sy))]; gsc={(sx,sy):0.0}; parent={}; closed=set()
    while openh:
        f,g,cur=heapq.heappop(openh)
        if cur in closed: continue
        if cur==(gx,gy):
            path=[cur]
            while cur in parent: cur=parent[cur]; path.append(cur)
            return list(reversed(path))
        closed.add(cur)
        if len(closed)>limit: return None
        cx,cy=cur
        for dx,dy,cost in DIRS:
            nx,ny=cx+dx,cy+dy
            if blocked(nx,ny): continue
            if dx and dy and (blocked(cx+dx,cy) or blocked(cx,cy+dy)): continue
            ng=g+cost; old=gsc.get((nx,ny))
            if old is None or ng<old-1e-9:
                gsc[(nx,ny)]=ng; parent[(nx,ny)]=cur
                heapq.heappush(openh,(ng+octile(nx,ny,gx,gy)+0.01*len(closed),ng,(nx,ny)))
    return None

def simplify(path,L,pad_block,track_block,allow):
    def blocked(ix,iy):
        if ix<0 or iy<0 or ix>=NX or iy>=NY: return True
        if (ix,iy) in allow: return False
        return bool(pad_block[L][iy,ix] or track_block[L][iy,ix])
    def clear(a,b):
        x0,y0=a; x1,y1=b; dx,dy=x1-x0,y1-y0; n=max(abs(dx),abs(dy))
        for k in range(1,n):
            if blocked(int(round(x0+dx*k/n)),int(round(y0+dy*k/n))): return False
        return True
    def dir_ok(a,b):
        dx=b[0]-a[0]; dy=b[1]-a[1]
        return dx==0 or dy==0 or abs(dx)==abs(dy)
    out=[path[0]]; i=0; n=len(path)
    while i<n-1:
        j=n-1
        while j>i+1:
            if dir_ok(path[i],path[j]) and clear(path[i],path[j]): break
            j-=1
        out.append(path[j]); i=j
    return out

def snap(p): return (int(round(p['x']/STEP)),int(round(p['y']/STEP)))

def dist_seg(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; l2=dx*dx+dy*dy
    if l2==0: return math.hypot(px-x1,py-y1)
    t=max(0.0,min(1.0,((px-x1)*dx+(py-y1)*dy)/l2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--board',default=r'tools\split_rebuild_20261126\.work\auth\b1_clean.json')
    ap.add_argument('--base-plan',default=r'tools\split_rebuild_20261126\.work\auth\b1_grid_plan.json')
    ap.add_argument('--report',default=r'tools\split_rebuild_20261126\.work\auth\b1_grid_route_report.json')
    ap.add_argument('--out',default=r'tools\split_rebuild_20261126\.work\auth\b1_final_plan.json')
    ap.add_argument('--out-report',default=r'tools\split_rebuild_20261126\.work\auth\b1_final_route_report.json')
    args=ap.parse_args(); t0=time.time()
    d=json.load(open(args.board,encoding='utf-8')); base=json.load(open(args.base_plan,encoding='utf-8'))
    rep=json.load(open(args.report,encoding='utf-8'))
    pads_all=[]; nets=defaultdict(list)
    for c in d['components']:
        for p in c['pads']:
            if not p.get('net'): continue
            p=dict(p); p['ref']=c['designator']; p['pad']=p.get('padNumber'); pads_all.append(p); nets[p['net']].append(p)
    import numpy as np
    pad_block={L:np.zeros((NY,NX),dtype=bool) for L in LAYERS}
    track_block={L:np.zeros((NY,NX),dtype=bool) for L in LAYERS}
    via_pad=np.zeros((NY,NX),dtype=bool)
    for p in pads_all:
        ls=LAYERS if p.get('layer')==12 else [p.get('layer')]
        ls=[L for L in ls if L in LAYERS]
        raster_pad(pad_block,p,ls,PAD_INFLATE)
        raster_pad({1:via_pad},p,[1],VIA_INFLATE)
    for L in LAYERS:
        pad_block[L][0:4,:]=True; pad_block[L][-4:, :]=True; pad_block[L][:,0:4]=True; pad_block[L][:,-4:]=True
    via_pad[0:4,:]=True; via_pad[-4:, :]=True; via_pad[:,0:4]=True; via_pad[:,-4:]=True
    # 已布铜
    segs=[]
    for n in base:
        for s in n['lines']:
            L=LAYERS[s['Layer']]
            segs.append((L,s['X1'],s['Y1'],s['X2'],s['Y2'],n['net']))
            raster_line(track_block,L,s['X1'],s['Y1'],s['X2'],s['Y2'],TRACK_INFLATE)
    print('base nets',len(base),'segs',len(segs))
    failed=[f for f in rep['failed'] if f['net'] in nets]
    # 只处理有 1 个 SMD + 其余 TH 的网
    todo=[]
    for f in failed:
        pins=nets[f['net']]
        smd=[p for p in pins if p.get('layer')!=12]
        th=[p for p in pins if p.get('layer')==12]
        if len(smd)==1 and len(th)>=1: todo.append((f,pins,smd[0],th))
    print('via todo',len(todo))
    extra=[]; extra_rep=[]; fail=[]
    layers_cycle=[15,16,17,18,1]
    for idx,(f,pins,smd,th) in enumerate(todo):
        # 候选 via 点在 SMD 左侧（朝板内）
        best=None
        for dx in [-40,-46,-52,-58,-64,-70,-80,-90,-100,40,46,52,58,64,70,80]:
            for dy in [0,5,-5,10,-10,15,-15,20,-20,25,-25,30,-30,40,-40,50,-50]:
                x=smd['x']+dx; y=smd['y']+dy
                ix,iy=int(round(x/STEP)),int(round(y/STEP)); x,y=ix*STEP,iy*STEP
                if ix<5 or iy<5 or ix>=NX-5 or iy>=NY-5: continue
                if via_pad[iy,ix]: continue
                # 与已布铜/即将布的 via 距离 >=21
                ok=True
                for (L,x1,y1,x2,y2,net) in segs:
                    if dist_seg(x,y,x1,y1,x2,y2)<=21+1e-6: ok=False; break
                if not ok: continue
                for e in extra:
                    for vx,vy in e['vias']:
                        if math.hypot(x-vx,y-vy)<30: ok=False; break
                    if not ok: break
                if not ok: continue
                # 底短引线：pad center -> via，用 bottom A* 走
                own=pad_allow(smd,PAD_INFLATE)
                stub_path=astar(2, (int(round(smd['x']/STEP)),int(round(smd['y']/STEP))), (ix,iy),
                               pad_block, track_block, own, limit=200000)
                if stub_path is None: continue
                best=(x,y,stub_path); break
            if best: break
        if not best:
            fail.append({'net':f['net'],'error':'no via site'}); print('FAIL no via',f['net']); continue
        vx,vy,stub_path=best
        Llayers=[layers_cycle[idx%len(layers_cycle)]] + [z for z in [15,16,17,18,1,2] if z!=layers_cycle[idx%len(layers_cycle)]]
        # inner 路径
        lines=None; Lsel=None; err=None
        for L in Llayers:
            allow=set()
            for p in pins: allow |= pad_allow(p,PAD_INFLATE)
            nodes=[{'x':vx,'y':vy,'ref':'VIA','pad':''}]+th
            # MST 从 via 出发
            edges=[]
            for i in range(len(nodes)):
                for j in range(i+1,len(nodes)):
                    edges.append((math.hypot(nodes[i]['x']-nodes[j]['x'],nodes[i]['y']-nodes[j]['y']),i,j))
            edges.sort(); par=list(range(len(nodes)))
            def find(a):
                while par[a]!=a: par[a]=par[par[a]]; a=par[a]
                return a
            def union(a,b):
                ra,rb=find(a),find(b)
                if ra!=rb: par[ra]=rb
            lines=[]; err=None
            for dd,i,j in edges:
                if find(i)==find(j): continue
                A=nodes[i]; B=nodes[j]; sa=(int(round(A['x']/STEP)),int(round(A['y']/STEP))); sb=(int(round(B['x']/STEP)),int(round(B['y']/STEP)))
                path=astar(L,sa,sb,pad_block,track_block,allow,limit=800000)
                if path is None: err=f'{A.get("ref","VIA")}->{B["ref"]}.{B["pad"]}'; break
                path=simplify(path,L,pad_block,track_block,allow)
                pts=[(A['x'],A['y'])]+[(ix*STEP,iy*STEP) for ix,iy in path]+[(B['x'],B['y'])]
                clean=[pts[0]]
                for q in pts[1:]:
                    if abs(q[0]-clean[-1][0])<1e-6 and abs(q[1]-clean[-1][1])<1e-6: continue
                    clean.append(q)
                for k in range(len(clean)-1):
                    x1,y1=clean[k]; x2,y2=clean[k+1]
                    if abs(x1-x2)<1e-6 and abs(y1-y2)<1e-6: continue
                    lines.append({'Layer':LAYERS.index(L),'X1':round(x1,3),'Y1':round(y1,3),'X2':round(x2,3),'Y2':round(y2,3)})
                union(i,j)
            if err is None: Lsel=L; break
        if err:
            fail.append({'net':f['net'],'error':err}); print('FAIL inner',f['net'],err); continue
        # bottom stub（实际 A* 路径）
        stub_pts=[(smd['x'],smd['y'])]+[(ix*STEP,iy*STEP) for ix,iy in stub_path]+[(vx,vy)]
        stub_lines=[]
        clean=[stub_pts[0]]
        for q in stub_pts[1:]:
            if abs(q[0]-clean[-1][0])<1e-6 and abs(q[1]-clean[-1][1])<1e-6: continue
            clean.append(q)
        for k in range(len(clean)-1):
            x1,y1=clean[k]; x2,y2=clean[k+1]
            if abs(x1-x2)<1e-6 and abs(y1-y2)<1e-6: continue
            stub_lines.append({'Layer':LAYERS.index(2),'X1':round(x1,3),'Y1':round(y1,3),'X2':round(x2,3),'Y2':round(y2,3)})
        all_lines=stub_lines+lines
        # 记账
        for s in all_lines:
            L=LAYERS[s['Layer']]; raster_line(track_block,L,s['X1'],s['Y1'],s['X2'],s['Y2'],TRACK_INFLATE)
            segs.append((L,s['X1'],s['Y1'],s['X2'],s['Y2'],f['net']))
        # via 自身占位（所有层）
        for L in LAYERS:
            for iy in range(max(0,int((vy-21)//STEP)),min(NY-1,int((vy+21)//STEP)+1)+1):
                for ix in range(max(0,int((vx-21)//STEP)),min(NX-1,int((vx+21)//STEP)+1)+1):
                    if math.hypot(ix*STEP-vx,iy*STEP-vy)<=21: track_block[L][iy,ix]=True
        extra.append({'net':f['net'],'width':TRACK_W,'lines':all_lines,'vias':[[vx,vy]],'failed':False})
        extra_rep.append({'net':f['net'],'layer':LNAME[Lsel],'via':[vx,vy],'lines':len(all_lines)})
        print(f'[{idx+1}/{len(todo)}] {f["net"]} via=({vx},{vy}) L{LNAME[Lsel]} lines={len(all_lines)}')
    final=base+extra
    json.dump(final,open(args.out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'plan_nets':len(final),'base':len(base),'via_nets':len(extra),'failed':fail,'extra':extra_rep,'elapsed':round(time.time()-t0,1)},open(args.out_report,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('DONE final',len(final),'via',len(extra),'fail',len(fail),'elapsed',round(time.time()-t0,1))

if __name__=='__main__': main()
