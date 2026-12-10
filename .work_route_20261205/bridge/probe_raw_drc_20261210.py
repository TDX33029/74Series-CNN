#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读探针: 原生DRC原始违规明细 (B06b3/B12-1/B04R-8)。持edalock, 不写板。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
boards=sys.argv[1].split(',')
out={}
with eda_lock(timeout=7200, tag='probe-raw-20261210'):
    win=PF.window(); print('window',win,flush=True)
    for board in boards:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        n=PF.ready(base,pcb,proj,win)
        print(board,'ready comps',n,'open_rc',rc,flush=True)
        d0=PF.drc_run(base)
        if not isinstance(d0,dict):
            out[board]={'error':'drc none'}; continue
        res=d0.get('result') if isinstance(d0.get('result'),dict) else d0
        vs=res.get('violations') or []
        counts=res.get('counts') or {}
        groups=collections.Counter()
        samples={}
        for v in vs:
            key=(v.get('rule'),v.get('objType'),v.get('obj1Type'),v.get('obj2Type'),v.get('net'))
            groups[key]+=1
            samples.setdefault(key,v)
        print(board,'counts',counts,'nviol',len(vs),flush=True)
        for k,c in groups.most_common(15):
            print('  ',c,k,'|',str(samples[k].get('message'))[:140],flush=True)
        out[board]={'counts':counts,'groups':[[str(k),c,str(samples[k].get('message'))[:200]] for k,c in groups.most_common(30)],'violations':vs[:400]}
        json.dump(out,open('.work_route_20261205/bridge/probe_raw_drc_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
