#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 L18探针（持edalock只读）：pour-list六定义复核 + poured分层条目计数 + SL紧固参数。
重点: L18 POUR6为何无填充条目 —— 对比其它五层poured条目数/几何可用性。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B13_LUT_REF'
out={'board':board}
with eda_lock(timeout=7200,tag='b13-l18probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    out['open_rc']=rc; out['ready']=PF.ready(base,pcb,proj,win)
    rc,so=PF.call(['pcb','pour-list']+base,900)
    rows=(PF.jl(so) or {}).get('result',{}).get('pours') or []
    out['pours']=[{k:r.get(k) for k in ('layer','net','pourName','primitiveId','fillMethod','lineWidth','geometryAvailable','locked','priority')} for r in rows]
    rc,so=PF.call(['pcb','poured-list']+base,900)
    d=PF.jl(so) or {}
    res=d.get('result') or {}
    arr=res.get('poured') or res.get('fills') or res.get('items') or []
    # 结构未知时原样存入截断
    out['poured_list_keys']=list(res.keys()) if isinstance(res,dict) else type(res).__name__
    if isinstance(arr,list):
        out['poured_arr']=[{'layer':a.get('layer'),'net':a.get('net'),'n_fills':len(a.get('fills') or []),'pourPrimitiveId':a.get('pourPrimitiveId')} for a in arr if isinstance(a,dict)]
    else:
        out['poured_arr_raw']=str(res)[:3000]
    # dump 命令试探
    for cmd in (['pcb','dump']+base,):
        rc2,so2=PF.call(cmd,1200)
        out['dump_rc']=rc2
        dd=PF.jl(so2)
        if isinstance(dd,dict):
            out['dump_keys']=list(dd.keys())
            r=(dd.get('result') or {}) if isinstance(dd.get('result'),dict) else {}
            out['dump_result_keys']=list(r.keys()) if isinstance(r,dict) else str(type(r))
            pours2=r.get('pours') or r.get('pour') or (dd.get('pours'))
            out['dump_pours']=str(pours2)[:2000]
        else:
            out['dump_tail']=(so2 or '')[-1000:]
json.dump(out,open('.work_route_20261205/bridge/B13_l18_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('pours:',json.dumps(out.get('pours'),ensure_ascii=False))
print('poured_arr:',out.get('poured_arr'))
print('dump_rc:',out.get('dump_rc'),'keys:',out.get('dump_keys'),'pours:',str(out.get('dump_pours'))[:600])
