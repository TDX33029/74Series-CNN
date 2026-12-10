#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只收GND/+5V电源(PF.one但POWER仅GND/+5V, +VLED留用户)。用法: python PF_gnd5v_20261210.py <board>"""
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
PF.POWER={'GND','+5V'}
rec={'board':board,'mode':'GND/+5V only, VLED skipped'}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=14400, tag='PF-gnd5v'):
    # PF.one rounds with filtered POWER; heartbeat not needed (rounds are short, lock re-checked by caller script lifetime)
    try:
        r=PF.one(board, rounds=4)
        rec['pf_one']=str(r)[:800]
    except Exception as e:
        rec['pf_one_error']=repr(e)[:400]; print('PF.one error',e,flush=True)
    # final verify with native DRC, classify by net
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    d1=PF.drc_run(base); vs=viols_of(d1)
    rec['final_counts']=counts_of(d1)
    by=collections.Counter()
    for v in vs: by[(v.get('rule'),v.get('net'))]+=1
    rec['final_by_rule_net']=[[str(k),c] for k,c in by.most_common(20)]
    print('FINAL counts',rec['final_counts'],flush=True)
    for k,c in by.most_common(12): print(' ',c,k,flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S')
        p=f'.work_route_20261205/dumps_now/{board}.json'
        if os.path.exists(p): shutil.copy(p,p+f'.bak_gnd5v_{ts}')
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
        rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
    json.dump(rec,open(f'.work_route_20261205/bridge/PF_gnd5v_{board}.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
