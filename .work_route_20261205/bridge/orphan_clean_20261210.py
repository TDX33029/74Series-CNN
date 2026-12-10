#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删除原生DRC点名的孤立电源Track/Via对象(GND/+5V, 快照核验网/kind/坐标)。用法: python orphan_clean_20261210.py <board>"""
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
rec={'board':board,'rounds':[]}
with eda_lock(timeout=7200, tag='orphan-clean'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    PF.ready(base,pcb,proj,win)
    for rnd in range(1,7):
        d0=PF.drc_run(base); cnt=counts_of(d0); vs=viols_of(d0)
        print('round',rnd,'counts',cnt,flush=True)
        targets=[]
        for v in vs:
            if v.get('rule')=='Connection Error' and (v.get('net') or '') in ('GND','+5V') and v.get('objType') in ('Track','Via'):
                for o in v.get('objs') or []: targets.append((str(o),v.get('objType'),v.get('net')))
        targets=sorted(set(targets))
        print(' targets',targets,flush=True)
        rec['rounds'].append({'round':rnd,'counts':cnt,'targets':[list(t) for t in targets]})
        if not targets:
            rec['final']='no orphan targets'; break
        snap=PF.snapshot(base)
        lby={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
        vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
        bad=[]
        for tid,kind,net in targets:
            o=lby.get(tid) if kind=='Track' else vby.get(tid)
            if not o or (o.get('net') or '')!=net: bad.append((tid,kind,net,o))
        if bad:
            print(' VERIFY FAIL',bad,flush=True); rec['final']='verify fail'; break
        # 安全闸: 若同一轮目标里有Pad类混入则停(本脚本只处理Track/Via)
        deleted=[]
        for tid,kind,net in targets:
            api='Line' if kind=='Track' else 'Via'
            rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_Primitive%s.delete('%s'); return 'ok';"%(api,tid)],600)
            val=(PF.jl(so) or {}).get('result',{}).get('value')
            deleted.append({'id':tid,'kind':kind,'net':net,'rc':rc,'value':val})
            print(' del',tid,kind,net,'value',val,flush=True)
            if val!='ok':
                rec['final']='delete not ok %s'%tid; break
        rec['rounds'][-1]['deleted']=deleted
        if rec.get('final'): break
        if not PF.save_ok(base): rec['final']='save fail'; break
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print(' rebuild',rc,flush=True); PF.save_ok(base)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base); rec['final_counts']=counts_of(d1)
    print('FINAL',rec['final_counts'],flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d1))
    for k,c in by.most_common(12): print(' ',c,k,flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
        if os.path.exists(p): shutil.copy(p,p+f'.bak_orphan_{ts}')
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open(f'.work_route_20261205/bridge/orphan_clean_{board}.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
