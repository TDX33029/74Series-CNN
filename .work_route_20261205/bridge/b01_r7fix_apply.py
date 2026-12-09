#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r7 补写（一次性，持edalock）：
- 删同心孔 ca0ca633(3359.1,-247) 与 e1fd32cf(3359.1,-1982.6)（Hole-to-Hole 0mil）；
- 补写未落盘 7 段（几何取 r7_probe missing）；
- 同点对接：焊盘中心->既有同网线起点的同层 5mil 压铜段（U1024.13 中心->5c4f96d2起
  / U1025.20 中心->becced2d终点，均已探针合法 EXTRA=0）；
- save + pour-rebuild x2 + 原生DRC。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
probe=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r7_probe.json',encoding='utf-8'))
ADDS=[tuple(s) for s in probe['missing_segs']]
ADDS+=[
    ('+5V',1,3359.1,-247.0,3364.1,-244.0),   # U1024.13 中心压 5c4f96d2 铜面（自焊盘中心引出5mil探针段）
    ('+5V',18,3359.1,-1982.6,3364.1,-1979.6), # U1025.20 中心压 becced2d 铜面
]
DEL_VIA_SHORT=['ca0ca633','e1fd32cf']
rec={'board':board,'deleted_vias':[],'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b01-r7fix'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r7fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    idmap_v={}
    for v in snap0['copper']['vias']:
        idmap_v[str(v.get('primitiveId') or '')[:8]]=str(v.get('primitiveId') or '')
    missing=[s for s in DEL_VIA_SHORT if s not in idmap_v]
    if missing:
        rec['error']='同心孔不在现场，中止：%s'%missing
        log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r7fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    d0=PF.drc_run(base)
    def counts(d1):
        res=d1.get('result') if isinstance(d1,dict) else None
        return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    rec['before_counts']=counts(d0); log('写前 DRC counts=%s'%rec['before_counts'])
    for short in DEL_VIA_SHORT:
        pid=idmap_v[short]
        code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%pid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_vias'].append({'id':pid,'rc':rc})
        if rc!=0: rec['failed'].append({'del_via':short,'rc':rc}); log(' del via FAIL %s rc=%d'%(short,rc))
    log('deleted vias=%d failed=%d'%(len(rec['deleted_vias']),len(rec['failed'])))
    for (net,lay,x1,y1,x2,y2) in ADDS:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written'].append({'net':net,'layer':lay,'x1':x1,'y1':y1,'x2':x2,'y2':y2})
        else: rec['failed'].append({'line':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-200:]}); log(' track FAIL %s L%s (%s,%s)->(%s,%s)'%(net,lay,x1,y1,x2,y2))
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
        rec['after_counts']=counts(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s'%(rec['after_counts'],rec['after_passed']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        bak='.work_route_20261205/dumps_now/%s.json.bak_r7fix_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r7fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'written=',len(rec.get('written') or []),'failed=',len(rec.get('failed') or []))
