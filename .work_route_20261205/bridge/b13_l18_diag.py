#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 L18诊断（持edalock）：SL紧固/规则层栈核查 + L18填充条目数现场直读。只读。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B13_LUT_REF'
out={'board':board}
with eda_lock(timeout=7200,tag='b13-l18diag'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    out['open_rc']=rc; out['ready']=PF.ready(base,pcb,proj,win)
    for label,cmd in [('stackup',['pcb','stackup','get']+base),
                      ('rules',['pcb','rules','get']+base),
                      ('dump',['pcb','dump']+base)]:
        rc,so=PF.call(cmd,1200)
        d=PF.jl(so) or {}
        out[label]={'rc':rc,'keys':list(d.keys()) if isinstance(d,dict) else str(type(d))}
        txt=str(so or '')
        out[label]['tail'] = txt[-2500:]
        if label=='dump' and isinstance(d,dict):
            r=(d.get('result') or {}) if isinstance(d.get('result'),dict) else d
            out['dump_copperLayers']=r.get('copperLayers') or d.get('copperLayers')
            out['dump_rules']=str(r.get('rules') or d.get('rules'))[:1500]
            out['dump_partial']=str(r.get('partial') or d.get('partial'))[:500]
json.dump(out,open('.work_route_20261205/bridge/B13_l18_diag.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for k in ('stackup','rules','dump'):
    print('==',k,'rc',out[k]['rc'],'keys',out[k]['keys'])
    print(out[k]['tail'][-1200:])
print('copperLayers',out.get('dump_copperLayers'),'partial',out.get('dump_partial'))
