#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 fix3（一次性，持edalock）：删 fix2 半成品 218 段（精确ID），写 45 度计划 74 段+19 孔，
save + pour-rebuild x2 + 原生 DRC 复验并落盘。斜段用 pcb track 原生坐标（盘面已有1886段斜线先例）。"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B06A_CONV2_b2'
plan=json.load(open('.work_route_20261205/bridge/%s_45_plan.json'%board))
segs=[tuple(s) for s in plan['segs']]; vias=[tuple(v) for v in plan['vias']]
assert len(segs)==74 and len(vias)==19, (len(segs), len(vias))
DEL_LINES=json.load(open('.work_route_20261205/bridge/%s_partial_new_lines.json'%board))
assert len(DEL_LINES)==218, len(DEL_LINES)
rec={'board':board,'deleted_lines':[],'deleted_vias':[],'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b06b2-fix3'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix3.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    present={l['primitiveId'] for l in snap0['copper']['lines']}
    missing=[i for i in DEL_LINES if i not in present]
    if missing:
        rec['error']='半成品删集 %d 段不在现场，中止：%s'%(len(missing),missing[:5])
        log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix3.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    d0=PF.drc_run(base)
    c0=((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'),dict) else None) or (d0.get('counts') if isinstance(d0,dict) else None) or {}
    rec['before_counts']=c0; log('写前 DRC counts=%s'%c0)
    for did in DEL_LINES:
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%did
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_lines'].append({'id':did,'rc':rc})
        if rc!=0: rec['failed'].append({'del_line':did[:8],'rc':rc}); log(' del line FAIL %s rc=%d'%(did[:8],rc))
    log('deleted lines=%d failed=%d'%(len(rec['deleted_lines']),len(rec['failed'])))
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
        bak='.work_route_20261205/dumps_now/%s.json.bak_fix3_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix3.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'written=',len(rec.get('written') or []),'failed=',len(rec.get('failed') or []))
