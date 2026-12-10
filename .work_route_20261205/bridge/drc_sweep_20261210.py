#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量DRC盘点(只读): 剩余板逐板PF.drc_run, 按净类分类。增量落盘, 持edalock。
跳过今晨已扫28板(见MORNING), 含B01(只读)。VLED单独计数不拦截。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
MORNING={'B04R_CONV1-2','B09A_FC2_b5','B08A_FC1_b6','B07A_POOL2_b4','B09A_FC2_b10','B10A_ARGMAX_b1','B05A_POOL1_b1','B05A_POOL1_b4','B08A_FC1_b10','B06A_CONV2_b3','B06A_CONV2_b5','B06A_CONV2_b6','B12-1_HOSTIO','B08A_FC1_b5','B03-7_MEMORY','B04R_CONV1-8','B07A_POOL2_b1','B04R_CONV1-11','B06A_CONV2_b7','B06A_CONV2_b2','B03-2_MEMORY','B03-3_MEMORY','B03-4_MEMORY','B03-5_MEMORY','B03-6_MEMORY','B12-2_HOSTIO','B12-3_HOSTIO','B13_LUT_REF'}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
OUT='.work_route_20261205/bridge/drc_sweep_20261210.json'
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
boards=sorted([b for b in bd if b not in MORNING])
print('boards to sweep',len(boards),boards,flush=True)
res=json.load(open(OUT,encoding='utf-8')) if os.path.exists(OUT) else {}
with eda_lock(timeout=28800, tag='drc-sweep'):
    win=PF.window(); print('win',win,flush=True)
    cur=None
    for i,board in enumerate(boards,1):
        if board in res and res[board].get('counts') is not None and '--redo' not in sys.argv:
            continue
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        if proj!=cur:
            PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
            time.sleep(2); cur=proj
            # window may have changed after project switch? re-resolve
            w2=PF.window()
            if w2 and w2!=win: win=w2; base=['--doc',pcb,'--project',proj,'--window',win]; print('win refreshed',win,flush=True)
        if not PF.open_doc_api(pcb,win):
            PF.ready(base,pcb,proj,win)
        d0=PF.drc_run(base)
        if not isinstance(d0,dict) or not (counts_of(d0) or viols_of(d0) or d0.get('passed') is not None):
            # drc_run returns None on failure; counts {} + passed True is a real empty result.
            # Distinguish: drc_run already retries 3x; if None -> record error
            if d0 is None:
                res[board]={'error':'drc none','at':time.strftime('%Y-%m-%d %H:%M')}
                print(i,board,'DRC NONE',flush=True)
                json.dump(res,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
                continue
        vs=viols_of(d0); cnt=counts_of(d0)
        by=collections.Counter(); sig=set(); gnd5=[]
        for v in vs:
            by[(v.get('rule'),v.get('net'))]+=1
            if v.get('rule')=='Connection Error':
                n=v.get('net') or ''
                if n in ('GND','+5V'): gnd5.append(n)
                elif n=='+VLED': pass
                elif n: sig.add(n)
        rec={'counts':cnt,'sig_nets':sorted(sig),'gnd5v_conn':len(gnd5),'by':[[str(k),c] for k,c in by.most_common(15)],'at':time.strftime('%Y-%m-%d %H:%M')}
        # non-VLED flywire verdict: any Clearance, or Connection with net != +VLED (incl None net?), Netlist separate
        bad=[]
        for v in vs:
            if v.get('rule')=='Clearance Error': bad.append(v)
            elif v.get('rule')=='Connection Error' and (v.get('net') or '')!='+VLED': bad.append(v)
        rec['nonvled_bad']=len(bad); rec['violations']=vs[:200]
        res[board]=rec
        json.dump(res,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print(i,'/',len(boards),board,'counts',cnt,'sig',len(sig),'gnd5v',len(gnd5),'nonvled_bad',len(bad),flush=True)
print('DONE')
for b in boards:
    r=res.get(b,{})
    print(b, r.get('counts'), 'nonvled_bad',r.get('nonvled_bad'),'sig',r.get('sig_nets'))
