#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b8 PCB阶段: 快照->import-changes->恢复位移->rip全铜->22IC按计划落位->连接器零位移+焊盘网复核。
用法: EDA_WINDOW=<id> python b06b8_pcb_import_place_20261211.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b8'; PROJ='e454e80a3103434389e53635d4a89db0'; PCB='e7043881cedd9ec8'
PLAN=json.load(open(ROOT+'/.work_route_20261205/bridge/B06b8_ic_placement_plan.json',encoding='utf-8'))
NEW=['U8001','U8002','U8043','U8044','U8046','U8047','U8048','U8049','U8050','U8051']
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
def padnetmap(snap):
    m={}
    for c in snap['components']:
        if c.get('designator') in ('J1','J2','J3','J4'):
            m[c.get('designator')]={str(p.get('padNumber')):(p.get('net') or '') for p in c.get('pads') or []}
    return m
with eda_lock(timeout=7200, tag='b06b8-pcb-stage'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',PCB,'--project',PROJ,'--window',win]
    PF.call(['project','open','--project-uuid',PROJ,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(PCB,win)
    print('ready',PF.ready(base,PCB,PROJ,win),flush=True)
    snap0=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S')
    p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_b8repair_{ts}')
    json.dump(snap0,open(f'.work_route_20261205/bridge/{board}_snap_before_import.json','w',encoding='utf-8'),ensure_ascii=False)
    before={c.get('designator'):c for c in snap0['components']}
    conn0={k:ctr(before[k]) for k in ('J1','J2','J3','J4')}
    conn0_layer={k:before[k].get('layer') for k in conn0}
    conn0_rot={k:before[k].get('rotation') for k in conn0}
    padmap0=padnetmap(snap0)
    print('before comps',len(before),'conn',conn0,flush=True)
    # schematic uuid
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code','var b=await eda.dmt_Board.getAllBoardsInfo(); var x=b.filter(function(z){return z.pcb&&z.pcb.uuid==="%s";})[0]; return JSON.stringify({sch:x.schematic.uuid});'%PCB],600)
    schu=json.loads((PF.jl(so) or {}).get('result',{}).get('value'))['sch']
    print('sch uuid',schu,flush=True)
    rc,so=PF.call(['pcb','import-changes','--schematic',schu]+base,1800)
    print('import rc',rc,'tail:',(so or '')[-800:],flush=True)
    PF.call(['doc','reload','--doc',PCB,'--window',win],900); PF.open_doc_api(PCB,win); time.sleep(3)
    print('ready2',PF.ready(base,PCB,PROJ,win),flush=True)
    snap1=PF.snapshot(base)
    after={c.get('designator'):c for c in snap1['components']}
    added=sorted(set(after)-set(before)); lost=sorted(set(before)-set(after))
    print('after comps',len(after),'added',added,'lost',lost,flush=True)
    assert set(NEW)<=set(after), f'missing new {set(NEW)-set(after)}'
    assert not lost, lost
    # displaced pre-existing (excl connectors checked separately too)
    displaced=[]
    for des,c0 in before.items():
        c1=after.get(des)
        if not c1: continue
        d=math.hypot(ctr(c1)[0]-ctr(c0)[0],ctr(c1)[1]-ctr(c0)[1])
        r0=int(round(float(c0.get('rotation') or 0)))%360; r1=int(round(float(c1.get('rotation') or 0)))%360
        if d>2.0 or r0!=r1 or int(c1.get('layer') or 0)!=int(c0.get('layer') or 0):
            displaced.append((des,round(d,1),r0,r1))
    print('displaced pre-existing:',displaced,flush=True)
    # restore displaced (non-ICs must return; ICs will be repositioned by plan anyway, but restore first for clean state)
    for des,d,r0,r1 in displaced:
        c1=after[des]; need={}
        if r0!=r1: need['rotation']=r0
        if int(c1.get('layer') or 0)!=int(before[des].get('layer') or 0): need['layer']=int(before[des].get('layer'))
        if need:
            PF.call(['pcb','modify','--id',str(c1.get('primitiveId')),'--patch',json.dumps(need)]+base,600)
        bx,by=ctr(before[des])
        rc2,so2=PF.call(['pcb','modify','--id',str(c1.get('primitiveId')),'--center','--x','%.2f'%bx,'--y','%.2f'%by]+base,600)
        print(' restore',des,'rc',rc2,flush=True)
    print('save_ok after restore',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',PCB,'--window',win],900); PF.open_doc_api(PCB,win); time.sleep(3)
    snap1=PF.snapshot(base); after={c.get('designator'):c for c in snap1['components']}
    # connector check after restore
    for k in ('J1','J2','J3','J4'):
        cx,cy=ctr(after[k]); bx,by=conn0[k]
        print(' conn',k,'moved',round(math.hypot(cx-bx,cy-by),3),'layer',after[k].get('layer'),'rot',after[k].get('rotation'),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6 and after[k].get('layer')==conn0_layer[k] and int(round(float(after[k].get('rotation') or 0)))%360==int(round(float(conn0_rot[k] or 0)))%360
    assert padnetmap(snap1)==padmap0, 'connector pad nets changed!'
    print('connectors + padnets identical OK',flush=True)
    # rip all copper
    rc,so=PF.call(['pcb','rip-up','--doc',PCB,'--project',PROJ,'--window',win],1800)
    print('rip rc',rc,flush=True); assert rc==0
    print('save_ok rip',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',PCB,'--window',win],900); PF.open_doc_api(PCB,win); time.sleep(3)
    snap2=PF.snapshot(base); cur={c.get('designator'):c for c in snap2['components']}
    print('after rip lines',len(snap2['copper']['lines']),'vias',len(snap2['copper']['vias']),flush=True)
    # place 22 ICs per plan
    fails=[]
    for ref in sorted(PLAN.keys()):
        cc=cur.get(ref)
        if not cc: fails.append((ref,'missing')); continue
        need={}
        if int(round(float(cc.get('rotation') or 0)))%360!=0: need['rotation']=0
        if int(cc.get('layer') or 0)!=1: need['layer']=1
        if need:
            rc3,so3=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--patch',json.dumps(need)]+base,600)
            if rc3!=0: fails.append((ref,'patch',need)); continue
        rc3,so3=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%PLAN[ref]['x'],'--y','%.2f'%PLAN[ref]['y']]+base,600)
        if rc3!=0: fails.append((ref,'center',rc3,(so3 or '')[-160:]))
    print('place fails:',fails,flush=True)
    print('save_ok place',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',PCB,'--window',win],900); PF.open_doc_api(PCB,win); time.sleep(3)
    snap3=PF.snapshot(base); cur={c.get('designator'):c for c in snap3['components']}
    bad=[]
    for ref,xy in PLAN.items():
        cc=cur.get(ref)
        if not cc: bad.append((ref,'missing')); continue
        cx,cy=ctr(cc); d=math.hypot(cx-xy['x'],cy-xy['y'])
        if d>2.0: bad.append((ref,round(d,2)))
    print('verify bad:',bad[:20],'count',len(bad),flush=True)
    for k in ('J1','J2','J3','J4'):
        cx,cy=ctr(cur[k]); bx,by=conn0[k]
        print(' conn final',k,'moved',round(math.hypot(cx-bx,cy-by),3),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6
    assert padnetmap(snap3)==padmap0
    print('conn padnets final identical OK',flush=True)
    json.dump(snap3,open(f'.work_route_20261205/bridge/{board}_snap_packed.json','w',encoding='utf-8'),ensure_ascii=False)
    if not bad:
        shutil.copy(f'.work_route_20261205/bridge/{board}_snap_packed.json',f'.work_route_20261205/dumps_now/{board}.json')
        print('dumps_now updated',flush=True)
    assert not bad
print('DONE')
