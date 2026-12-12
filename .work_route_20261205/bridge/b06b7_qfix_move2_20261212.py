#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7 Q/R修复第二步移动: Q21051回东车道(3450,1202)(西车道与DIP通孔焊盘真冲突) + R6002 rot0移至(3437,470)(避开相交重叠)。
用法: EDA_WINDOW=<id> python b06b7_qfix_move2_20261212.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARD='B06A_CONV2_b7'
MOVES={'Q21051':(3450.0,1202.0),'R6002':(3437.0,470.0)}
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2)
def padnetmap(snap):
    m={}
    for c in snap['components']:
        if (c.get('designator') or '').startswith('J'):
            m[c['designator']]={str(p.get('padNumber')):(p.get('net') or '') for p in c.get('pads') or []}
    return m
def overlaps_l2(snap):
    L2=[c for c in snap['components'] if c.get('layer')==2]
    out=[]
    for i in range(len(L2)):
        for j in range(i+1,len(L2)):
            ba,bb=L2[i]['bbox'],L2[j]['bbox']
            ox=min(ba['maxX'],bb['maxX'])-max(ba['minX'],bb['minX']); oy=min(ba['maxY'],bb['maxY'])-max(ba['minY'],bb['minY'])
            if ox>0 and oy>0: out.append((L2[i]['designator'],L2[j]['designator'],round(ox,2),round(oy,2)))
    return out
with eda_lock(timeout=3600, tag='b06b7-qfix-move2'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base); cur0={c['designator']:c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in cur0 if k.startswith('J')}
    padmap0=padnetmap(snap0)
    for ref,(tx,ty) in MOVES.items():
        rc,so=PF.call(['pcb','modify','--id',str(cur0[ref]['primitiveId']),'--center','--x','%.2f'%tx,'--y','%.2f'%ty]+base,600)
        print(' move',ref,'->',(tx,ty),'rc',rc,flush=True); assert rc==0
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c['designator']:c for c in snap['components']}
    bad=[]
    for ref,(tx,ty) in MOVES.items():
        cx,cy=ctr(cur[ref]); d=math.hypot(cx-tx,cy-ty)
        print(' verify',ref,'center',round(cx,2),round(cy,2),'dist',round(d,3),'rot',cur[ref].get('rotation'),flush=True)
        if d>2.0: bad.append((ref,round(d,2)))
    for k,(bx,by) in conn0.items():
        cx,cy=ctr(cur[k]); assert math.hypot(cx-bx,cy-by)<=0.6,(k,cx-bx,cy-by)
    assert padnetmap(snap)==padmap0, 'connector padnets changed!'
    print('conn zero-move + padnets identical OK',flush=True)
    ov=overlaps_l2(snap)
    print('post-move2 L2 bbox overlaps:',ov,flush=True)
    assert not bad
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(p,p+f'.bak_qfix2_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
    # print moved pads for offline exact check
    for ref in ['Q6013','Q21033_B5','Q21051','Q6001','R6002']:
        c=cur[ref]
        print(ref,'pads:',[(p.get('padNumber'),p.get('net'),p.get('x'),p.get('y'),p.get('layer')) for p in c.get('pads') or []],flush=True)
print('DONE')
