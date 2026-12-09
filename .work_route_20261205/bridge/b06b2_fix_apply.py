#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 单板执行（一次性，持edalock）：
1) 从现场快照重读 idmap，精确删 named_ids 里的 73 个电源对象（线/孔按类型）；
2) 画 alt_final 的 239 段 + 20 孔（逐段 exact 已核）；
3) save + pour-rebuild x2 + 原生 DRC 复验并落盘。
任}-删失败/写失败即记 rec['error'] 并仍落盘，不自动回滚。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B06A_CONV2_b2'
named=set(json.load(open('.work_route_20261205/bridge/%s_named_ids.json'%board))['named_ids'])
alt=json.load(open('.work_route_20261205/bridge/%s_alt_final.json'%board))
rec={'board':board,'deleted_lines':[],'deleted_vias':[],'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b06b2-fix-apply'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    idmap_l={}; idmap_v={}
    for l in snap0['copper']['lines']: idmap_l[str(l.get('primitiveId'))[:8]]=str(l.get('primitiveId'))
    for v in snap0['copper']['vias']: idmap_v[str(v.get('primitiveId'))[:8]]=str(v.get('primitiveId'))
    # named 是全称 id；按全称直接删，找不到即中止
    miss=[i for i in named if i not in set(snap0['copper']['lines'][0].keys())]  # placeholder
    present_l=set(l['primitiveId'] for l in snap0['copper']['lines'])
    present_v=set(v['primitiveId'] for v in snap0['copper']['vias'])
    missing=[i for i in named if i not in present_l and i not in present_v]
    if missing:
        rec['error']='命名对象不在现场，中止：%s'%missing[:5]
        log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    d0=PF.drc_run(base)
    c0=((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'),dict) else None) or (d0.get('counts') if isinstance(d0,dict) else None) or {}
    rec['before_counts']=c0; log('写前 DRC counts=%s'%c0)
    for did in sorted(named):
        if did in present_l:
            code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%did
            rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
            rec['deleted_lines'].append({'id':did,'rc':rc})
            if rc!=0: rec['failed'].append({'del_line':did[:8],'rc':rc}); log(' del line FAIL %s rc=%d'%(did[:8],rc))
        else:
            code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%did
            rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
            rec['deleted_vias'].append({'id':did,'rc':rc})
            if rc!=0: rec['failed'].append({'del_via':did[:8],'rc':rc}); log(' del via FAIL %s rc=%d'%(did[:8],rc))
    log('deleted lines=%d vias=%d failed=%d'%(len(rec['deleted_lines']),len(rec['deleted_vias']),len(rec['failed'])))
    for (net,lay,x1,y1,x2,y2) in alt['segs']:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written'].append({'net':net,'layer':lay,'x1':x1,'y1':y1,'x2':x2,'y2':y2})
        else: rec['failed'].append({'line':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-160:]}); log(' track FAIL %s L%s (%s,%s)->(%s,%s)'%(net,lay,x1,y1,x2,y2))
    for (net,vx,vy) in alt['vias']:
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
        bak='.work_route_20261205/dumps_now/%s.json.bak_fix_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B06A_CONV2_b2_fix_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'written=',len(rec.get('written') or []),'failed=',len(rec.get('failed') or []))
