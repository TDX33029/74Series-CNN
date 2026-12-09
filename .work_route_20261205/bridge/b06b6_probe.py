#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b6探针（持edalock只读）：原生DRC基线 + 未连信号网定性。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b6'
out={'board':board}
def counts(d1):
    r=d1.get('result') if isinstance(d1,dict) else None
    return (r.get('counts') if isinstance(r,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b06b6-probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    out['open_rc']=rc; out['ready']=PF.ready(base,pcb,proj,win)
    d0=PF.drc_run(base)
    out['counts']=counts(d0); out['conn']=PF.conn_nets(d0)
    vs=(d0.get('violations') or []) if isinstance(d0,dict) else []
    out['violations']=[{k:v.get(k) for k in ('rule','objType','net','layer','objs','message')} for v in vs]
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B06A_CONV2_b6_snap_now.json','w',encoding='utf-8'),ensure_ascii=False)
    shutil_ok=True
    out['nlines']=len(snap['copper']['lines']); out['nvias']=len(snap['copper']['vias'])
    nets=sorted(set(v.get('net') for v in vs if v.get('rule')=='Connection Error' and v.get('net')))
    for net in nets:
        pads=[]
        for c in snap['components']:
            for p in c.get('pads') or []:
                if (p.get('net') or '')==net:
                    pads.append((c.get('designator'),p.get('pin'),(round(float(p['x']),1),round(float(p['y']),1)),p.get('layer')))
        cl=sum(1 for l in snap['copper']['lines'] if (l.get('net') or '')==net)
        cv=sum(1 for v in snap['copper']['vias'] if (v.get('net') or '')==net)
        print('%-40s pads=%d lines=%d vias=%d %s'%(net,len(pads),cl,cv,pads[:4]))
json.dump(out,open('.work_route_20261205/bridge/B06b6_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('counts',out['counts'],'conn',out['conn'])
for v in out['violations'][:12]: print(v['rule'],v['net'],v['objType'],v['message'][:100])
