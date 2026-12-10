#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批73板状态基线(只读): 逐板原生DRC, 按规则/网分类, 落盘 status_all_20261210.json。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
OUT='.work_route_20261205/bridge/status_all_20261210.json'
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
boards=sorted(bd.keys())
order={'B01_SUPERVISOR':0,'B02_TIMING':1}
def keyfn(b):
    import re
    m=re.match(r'(B\d\d)',b)
    return (m.group(1) if m else b, b)
boards.sort(key=keyfn)
res=json.load(open(OUT,encoding='utf-8')) if os.path.exists(OUT) else {}
with eda_lock(timeout=28800, tag='status-all'):
    win=PF.window(); print('win',win,'boards',len(boards),flush=True)
    cur=None
    for i,board in enumerate(boards,1):
        if board in res and res[board].get('counts') is not None and '--redo' not in sys.argv:
            continue
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        if proj!=cur:
            PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
            time.sleep(2); cur=proj
            w2=PF.window()
            if w2 and w2!=win: win=w2; base=['--doc',pcb,'--project',proj,'--window',win]
        if not PF.open_doc_api(pcb,win): PF.ready(base,pcb,proj,win)
        d0=PF.drc_run(base)
        if d0 is None:
            res[board]={'error':'drc none','at':time.strftime('%Y-%m-%d %H:%M')}
            print(i,board,'DRC NONE',flush=True); json.dump(res,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1); continue
        vs=viols_of(d0); cnt=counts_of(d0)
        by=collections.Counter((v.get('rule'),v.get('net')) for v in vs)
        sig=sorted({v.get('net') for v in vs if v.get('rule')=='Connection Error' and v.get('net') and v.get('net') not in ('GND','+5V','+VLED')})
        gnd5=sum(1 for v in vs if v.get('rule')=='Connection Error' and v.get('net') in ('GND','+5V'))
        vled=sum(1 for v in vs if (v.get('net') or '')=='+VLED')
        # non-VLED bad: clearance involving non-VLED pair or connection non-VLED
        nonv=0
        for v in vs:
            if v.get('rule')=='Clearance Error':
                if (v.get('net') or '')!='+VLED' and '+VLED' not in str(v.get('message') or ''): nonv+=1
            elif v.get('rule')=='Connection Error' and (v.get('net') or '')!='+VLED': nonv+=1
        rec={'counts':cnt,'sig_nets':sig,'gnd5v_conn':gnd5,'vled_conn':vled,'nonvled_bad':nonv,'by':[[str(k),c] for k,c in by.most_common(15)],'at':time.strftime('%Y-%m-%d %H:%M')}
        res[board]=rec; json.dump(res,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print(i,'/',len(boards),board,cnt,'sig',len(sig),'gnd5v',gnd5,'vled',vled,'nonv',nonv,flush=True)
print('DONE')
