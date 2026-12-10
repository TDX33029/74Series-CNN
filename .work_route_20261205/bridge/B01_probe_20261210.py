#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01只读探针: 快照+pour-list+原生DRC明细分组。持edalock, 不写板。"""
import json, os, sys, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B01_SUPERVISOR'
with eda_lock(timeout=3600, tag='B01-probe'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,'proj',proj[:8],'pcb',pcb,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    print('open rc',rc,flush=True)
    n=PF.ready(base,pcb,proj,win); print('ready comps',n,flush=True)
    rc,so=PF.call(['pcb','pour-list']+base,600)
    print('pour-list rc',rc,flush=True); print((so or '')[:2000],flush=True)
    pours=(PF.jl(so) or {}).get('result',{})
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B01_snap_20261210.json','w',encoding='utf-8'),ensure_ascii=False)
    lines=snap['copper']['lines']; vias=snap['copper']['vias']
    print('lines',len(lines),'vias',len(vias),'comps',len(snap['components']),'poured entries',len(snap.get('poured') or []),flush=True)
    bynet=collections.Counter((l.get('net') or '') for l in lines)
    print('top nets by lines:',bynet.most_common(12),flush=True)
    vby=collections.Counter((v.get('net') or '') for v in vias)
    print('vias by net:',vby.most_common(8),flush=True)
    d0=PF.drc_run(base)
    res=d0.get('result') if isinstance(d0,dict) and isinstance(d0.get('result'),dict) else d0
    vs=(res.get('violations') or []) if isinstance(res,dict) else []
    counts=(res.get('counts') or {}) if isinstance(res,dict) else {}
    print('counts',counts,'nviol',len(vs),flush=True)
    groups=collections.Counter(); samples={}
    for v in vs:
        k=(v.get('rule'),v.get('objType'),v.get('net'))
        groups[k]+=1; samples.setdefault(k,v)
    for k,c in groups.most_common(25):
        print(' ',c,k,'|',str(samples[k].get('message'))[:150],flush=True)
    json.dump({'board':board,'counts':counts,'groups':[[str(k),c,str(samples[k].get('message'))[:250]] for k,c in groups.most_common(40)],'violations':vs,'pour_list_raw':(so or '')[:3000],'poured_n':len(snap.get('poured') or [])},open('.work_route_20261205/bridge/B01_probe_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
