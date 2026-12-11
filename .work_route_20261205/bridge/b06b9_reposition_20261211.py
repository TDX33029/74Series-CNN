#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b9: 按SA v3计划重排22->18颗IC(仅IC) + rip全铜 + 连接器零位移复核 + 快照。
用法: EDA_WINDOW=<id> python b06b9_reposition_20261211.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b9'
PLAN=json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b06b9_sa_plan_v3.json',encoding='utf-8'))
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
def padnetmap(snap):
    m={}
    for c in snap['components']:
        if c.get('designator','').startswith('J'):
            m[c.get('designator')]={str(p.get('padNumber')):(p.get('net') or '') for p in c.get('pads') or []}
    return m
with eda_lock(timeout=3600, tag='b06b9-reposition'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base); cur0={c.get('designator'):c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in cur0 if k.startswith('J')}
    padmap0=padnetmap(snap0)
    fails=[]
    for ref in sorted(PLAN.keys()):
        cc=cur0.get(ref)
        if not cc: fails.append((ref,'missing')); continue
        cx,cy=ctr(cc)
        if math.hypot(cx-PLAN[ref]['x'],cy-PLAN[ref]['y'])<=2.0: continue
        need={}
        if int(round(float(cc.get('rotation') or 0)))%360!=0: need['rotation']=0
        if int(cc.get('layer') or 0)!=1: need['layer']=1
        if need:
            rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--patch',json.dumps(need)]+base,600)
            if rc!=0: fails.append((ref,'patch')); continue
        rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%PLAN[ref]['x'],'--y','%.2f'%PLAN[ref]['y']]+base,600)
        if rc!=0: fails.append((ref,'center',rc))
    print('move fails:',fails,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','rip-up','--doc',pcb,'--project',proj,'--window',win],1800)
    print('rip rc',rc,flush=True); assert rc==0
    print('save_ok rip',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c.get('designator'):c for c in snap['components']}
    bad=[]
    for ref,xy in PLAN.items():
        cc=cur.get(ref)
        if not cc: bad.append((ref,'missing')); continue
        cx,cy=ctr(cc)
        if math.hypot(cx-xy['x'],cy-xy['y'])>2.0: bad.append((ref,round(math.hypot(cx-xy['x'],cy-xy['y']),1)))
    print('verify bad:',bad,flush=True)
    for k,(bx,by) in conn0.items():
        cx,cy=ctr(cur[k]); print(' conn',k,'moved',round(math.hypot(cx-bx,cy-by),3),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6
    assert padnetmap(snap)==padmap0
    print('conn padnets identical OK; lines',len(snap['copper']['lines']),flush=True)
    assert not bad
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    shutil.copy(p,p+f'.bak_reposition_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(PLAN,open(ROOT+f'/.work_route_20261205/bridge/{board}_ic_placement_plan_v3.json','w',encoding='utf-8'),indent=1)
    print('dumps_now updated',flush=True)
print('DONE')
