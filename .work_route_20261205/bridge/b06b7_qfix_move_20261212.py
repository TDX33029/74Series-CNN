#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7 Q/R错位修复第一阶段: rip 9个信号网 + 删4个Q pin2 GND过孔 + 移动5件 + 复核连接器零位移。
移动目标(bbox中心): Q6013(3320,1690) Q21033_B5(3320,958) Q21051(3320,1202) Q6001(3540.7,470) R6002 rot0(3400,470)。
用法: EDA_WINDOW=<id> python b06b7_qfix_move_20261212.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARD='B06A_CONV2_b7'
NETS=['AUTO_2N2768','AUTO_2N2766','AUTO_5N7981','AUTO_5N7984','AUTO_5N8120','AUTO_5N8118','AUTO_3N82','AUTO_3N84','DATA0']
MOVES={'Q6013':(3320.0,1690.0),'Q21033_B5':(3320.0,958.0),'Q21051':(3320.0,1202.0),'Q6001':(3540.7,470.0)}
R6002_ROT0=(3400.0,470.0)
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
with eda_lock(timeout=7200, tag='b06b7-qfix-move'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base); cur0={c['designator']:c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in cur0 if k.startswith('J')}
    padmap0=padnetmap(snap0)
    print('pre-move L2 overlaps:',overlaps_l2(snap0),flush=True)
    # GND via at each Q pin2 pad center
    gndvias=[]
    for q in ['Q6013','Q21033_B5','Q21051','Q6001']:
        p2=[p for p in cur0[q]['pads'] if str(p.get('padNumber'))=='2'][0]
        px,py=float(p2['x']),float(p2['y'])
        vv=[v for v in snap0['copper']['vias'] if v.get('net')=='GND' and math.hypot(float(v['x'])-px,float(v['y'])-py)<2]
        assert len(vv)==1,(q,vv)
        gndvias.append((q,vv[0]['primitiveId'],round(px,1),round(py,1)))
    print('GND vias to delete:',gndvias,flush=True)
    # rip signal nets
    rc,so=PF.call(['pcb','rip-up','--net',','.join(NETS)]+base,1800)
    print('rip rc',rc,flush=True); assert rc==0
    # delete GND vias
    for q,vid,px,py in gndvias:
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%vid],600)
        val=(PF.jl(so) or {}).get('result',{}).get('value')
        print(' del via',q,vid,val,flush=True); assert val=='ok'
    # moves Qs
    for ref,(tx,ty) in MOVES.items():
        rc,so=PF.call(['pcb','modify','--id',str(cur0[ref]['primitiveId']),'--center','--x','%.2f'%tx,'--y','%.2f'%ty]+base,600)
        print(' move',ref,rc,flush=True); assert rc==0
    # R6002 rot0 then center
    rc,so=PF.call(['pcb','modify','--id',str(cur0['R6002']['primitiveId']),'--patch',json.dumps({'rotation':0})]+base,600)
    print(' R6002 patch rot0 rc',rc,flush=True); assert rc==0
    rc,so=PF.call(['pcb','modify','--id',str(cur0['R6002']['primitiveId']),'--center','--x','%.2f'%R6002_ROT0[0],'--y','%.2f'%R6002_ROT0[1]]+base,600)
    print(' R6002 center rc',rc,flush=True); assert rc==0
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c['designator']:c for c in snap['components']}
    bad=[]
    tgts=dict(MOVES); tgts['R6002']=R6002_ROT0
    for ref,(tx,ty) in tgts.items():
        cx,cy=ctr(cur[ref]); d=math.hypot(cx-tx,cy-ty)
        print(' verify',ref,'center',round(cx,2),round(cy,2),'target',tx,ty,'dist',round(d,3),'rot',cur[ref].get('rotation'),flush=True)
        if d>2.0: bad.append((ref,round(d,2)))
    for k,(bx,by) in conn0.items():
        cx,cy=ctr(cur[k]); print(' conn',k,'moved',round(math.hypot(cx-bx,cy-by),3),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6
    assert padnetmap(snap)==padmap0, 'connector padnets changed!'
    left={n:sum(1 for l in snap['copper']['lines'] if l.get('net')==n) for n in NETS}
    print('ripped nets remaining lines:',left,flush=True)
    assert all(v==0 for v in left.values())
    ov=overlaps_l2(snap)
    print('post-move L2 overlaps:',ov,flush=True)
    assert not bad and not ov
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(p,p+f'.bak_qfix_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated; lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
print('DONE')
