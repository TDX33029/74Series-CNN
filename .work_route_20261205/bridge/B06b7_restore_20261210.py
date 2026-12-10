#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7恢复: 按导入前快照把36个被移位的已存器件逐件回位(--center设bbox中心), 连接器禁止动网只回位。回位后复核全件bbox。"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b7'
before=json.load(open('.work_route_20261205/bridge/B06b7_snap_before_import.json',encoding='utf-8'))
rec={'board':board}
def bbox_ctr(c):
    bb=c.get('bbox') or {}
    if bb:
        return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2)
    return (float(c.get('x') or 0),float(c.get('y') or 0))
with eda_lock(timeout=7200, tag='B06b7-restore'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B06b7_snap_after_import_live.json','w',encoding='utf-8'),ensure_ascii=False)
    cur={c.get('designator'):c for c in snap['components']}
    bmap={c.get('designator'):c for c in before['components']}
    # backup current (post-import) dumps_now copy already there; store live snap as bak
    ts=time.strftime('%Y%m%d_%H%M%S')
    shutil.copy('.work_route_20261205/bridge/B06b7_snap_after_import_live.json',f'.work_route_20261205/dumps_now/{board}.json.bak_postimport_{ts}')
    todo=[]
    for des,bc in bmap.items():
        cc=cur.get(des)
        if not cc: continue
        bx,by=bbox_ctr(bc); cx,cy=bbox_ctr(cc)
        if abs(bx-cx)>0.6 or abs(by-cy)>0.6 or bc.get('layer')!=cc.get('layer') or int(round(float(bc.get('rotation') or 0)))%360!=int(round(float(cc.get('rotation') or 0)))%360:
            todo.append((des,bc,cc,(bx,by)))
    # connectors first
    todo.sort(key=lambda t: (0 if t[0] in ('J1','J2','J3','J4') else 1, t[0]))
    print('to restore:',len(todo),[t[0] for t in todo],flush=True)
    rec['todo']=[t[0] for t in todo]
    fails=[]
    for des,bc,cc,(bx,by) in todo:
        pid=cc.get('primitiveId')
        # layer/rotation patch first if needed (separate call, --center cannot combine with rotation per K7; layer patch allowed?)
        need_patch = (bc.get('layer')!=cc.get('layer')) or (int(round(float(bc.get('rotation') or 0)))%360!=int(round(float(cc.get('rotation') or 0)))%360)
        if need_patch:
            patch={}
            if bc.get('layer')!=cc.get('layer'): patch['layer']=bc.get('layer')
            if int(round(float(bc.get('rotation') or 0)))%360!=int(round(float(cc.get('rotation') or 0)))%360: patch['rotation']=bc.get('rotation')
            rc,so=PF.call(['pcb','modify','--id',str(pid),'--patch',json.dumps(patch)]+base,600)
            print(' patch',des,patch,'rc',rc,flush=True)
            if rc!=0: fails.append((des,'patch rc=%s'%rc)); continue
        rc,so=PF.call(['pcb','modify','--id',str(pid),'--center','--x','%.2f'%bx,'--y','%.2f'%by]+base,600)
        print(' center',des,'->(%.1f,%.1f)'%(bx,by),'rc',rc,flush=True)
        if rc!=0: fails.append((des,'center rc=%s %s'%(rc,(so or '')[-160:])))
    print('fails:',fails,flush=True); rec['fails']=fails
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win)
    snap=PF.snapshot(base)
    cur={c.get('designator'):c for c in snap['components']}
    bad=[]
    for des,bc in bmap.items():
        cc=cur.get(des)
        if not cc: bad.append((des,'lost')); continue
        bx,by=bbox_ctr(bc); cx,cy=bbox_ctr(cc)
        d=math.hypot(bx-cx,by-cy)
        if d>2.0 or bc.get('layer')!=cc.get('layer'): bad.append((des,round(d,2),bc.get('layer'),cc.get('layer')))
    print('restore verify bad:',bad,flush=True); rec['verify_bad']=bad
    json.dump(snap,open('.work_route_20261205/bridge/B06b7_snap_restored.json','w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open('.work_route_20261205/bridge/B06b7_restore_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    if not bad:
        shutil.copy('.work_route_20261205/bridge/B06b7_snap_restored.json',f'.work_route_20261205/dumps_now/{board}.json')
        print('dumps_now updated',flush=True)
print('DONE')
