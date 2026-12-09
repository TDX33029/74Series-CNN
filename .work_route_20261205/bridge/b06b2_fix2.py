#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 第二次小修（一次性，持edalock）：
1) 精确删双孔新孔 092a9c46((1050,2200) +5V，与既有 a220487d 同坐标)，保留既有孔；
2) 写 fix2_plan 的 207 段 + 21 孔（A/B stub 汇入、E 长桥、894 长桥改 L18 前段、
   F 长桥、ccd8 链，全部离线 exact 复验 0 坏）；
3) save + pour-rebuild x2 + 原生 DRC 复验并落盘。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B06A_CONV2_b2'
plan=json.load(open('.work_route_20261205/bridge/%s_fix2_plan.json'%board))
segs=[tuple(s) for s in plan['segs']]; vias=[tuple(v) for v in plan['vias']]
assert len(segs)==207 and len(vias)==21, (len(segs),len(vias))
DEL_VIAS=['092a9c46']
rec={'board':board,'deleted_vias':[],'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b06b2-fix2'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    idmap_v={}
    for v in snap0['copper']['vias']:
        idmap_v[str(v.get('primitiveId'))[:8]]=str(v.get('primitiveId'))
    missing=[s for s in DEL_VIAS if s not in idmap_v]
    if missing:
        rec['error']='目标孔不在现场，删除中止：%s'%missing
        log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    d0=PF.drc_run(base)
    c0=((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'),dict) else None) or (d0.get('counts') if isinstance(d0,dict) else None) or {}
    rec['before_counts']=c0; log('写前 DRC counts=%s'%c0)
    for short in DEL_VIAS:
        did=idmap_v[short]
        code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%did
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_vias'].append({'id':did,'rc':rc}); log('del via %s rc=%d'%(short,rc))
        if rc!=0: rec['failed'].append({'del_via':short,'rc':rc})
    for (net,lay,x1,y1,x2,y2) in segs:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written'].append({'net':net,'layer':lay,'x1':x1,'y1':y1,'x2':x2,'y2':y2})
        else: rec['failed'].append({'line':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-160:]}); log(' track FAIL %s L%s (%s,%s)->(%s,%s)'%(net,lay,x1,y1,x2,y2))
    for (net,vx,vy) in vias:
        rc,so=PF.call(['pcb','via','--x','%.2f'%vx,'--y','%.2f'%vy,'--net',net,'--diameter',str(PF.VIA_D),'--hole',str(PF.VIA_H)]+base,600)
        if rc==0: rec['written'].append({'via':[net,vx,vy]}); log(' via OK %s (%s,%s)'%(net,vx,vy))
        else: rec['failed'].append({'via':[net,vx,vy],'tail':(so or '')[-160:]}); log(' via FAIL %s (%s,%s)'%(net,vx,vy))
    if rec['failed']:
        rec['error']='有失败 %d 项'%len(rec['failed'])
    elif not PF.save_ok(base):
        rec['error']='save 失败'
    else:
        log('save OK，pour-rebuild x2…')
        for i in range(2):
            rc,so=PF.call(['pcb','pour-rebuild']+base,2400); log(' pour-rebuild#%d rc=%d'%(i+1,rc))
            if not PF.save_ok(base): rec['error']='pour后save失败第%d轮'%(i+1); break
    if 'error' not in rec:
        d1=PF.drc_run(base)
        res=d1.get('result') if isinstance(d1,dict) else None
        counts=(res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
        rec['after_counts']=counts; rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s'%(counts,rec['after_passed']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        bak='.work_route_20261205/dumps_now/%s.json.bak_fix2_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'written=',len(rec.get('written') or []),'failed=',len(rec.get('failed') or []))
