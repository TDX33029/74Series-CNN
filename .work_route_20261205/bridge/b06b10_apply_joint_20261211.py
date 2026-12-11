#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b10: 移动U8024/Q606到联合解位置 + 存盘快照(不rip, 铜尚为空板状态)。用法: EDA_WINDOW=<id> python b06b10_apply_joint_20261211.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b10'
MOVES={'U8024':(2883.5,983.0),'Q606':(3453.4,1232.0)}
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
with eda_lock(timeout=3600, tag='b06b10-joint-apply'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base); cur0={c.get('designator'):c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in cur0 if k.startswith('J')}
    for ref,(tx,ty) in MOVES.items():
        cc=cur0.get(ref); assert cc, ref
        rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%tx,'--y','%.2f'%ty]+base,600)
        print(' move',ref,'rc',rc,'rot(keep)',cc.get('rotation'),flush=True); assert rc==0
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c.get('designator'):c for c in snap['components']}
    bad=[]
    for ref,(tx,ty) in MOVES.items():
        cx,cy=ctr(cur[ref])
        if math.hypot(cx-tx,cy-ty)>2.0: bad.append((ref,round(math.hypot(cx-tx,cy-ty),1)))
    print('bad:',bad,flush=True)
    for k,(bx,by) in conn0.items():
        cx,cy=ctr(cur[k]); print(' conn',k,'moved',round(math.hypot(cx-bx,cy-by),3),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6
    assert not bad
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    shutil.copy(p,p+f'.bak_joint_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated lines',len(snap['copper']['lines']),flush=True)
print('DONE')
