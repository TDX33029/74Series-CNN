#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}

def inspect(board):
    rec={'board':board}
    with eda_lock(timeout=1800,tag='inspect-'+board):
        proj,pcb=PF.resolve(board); win=PF.window()
        rec['win']=win; rec['proj']=proj; rec['pcb']=pcb
        if not win: rec['error']='window None'; return rec
        base=['--doc',pcb,'--project',proj,'--window',win]
        rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],600)
        rec['open_rc']=rc
        n=PF.ready(base,pcb,proj,win); rec['ready']=n
        d1=PF.drc_run(base)
        rec['counts']=counts(d1); rec['passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        snap=PF.snapshot(base)
        if snap and snap.get('copper') and snap['copper'].get('lines') is not None:
            fn='.work_route_20261205/bridge/%s_snap_now.json'%board
            ts=time.strftime('%Y%m%d_%H%M%S')
            try:
                shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,'.work_route_20261205/dumps_now/%s.json.bak_insp_%s'%(board,ts))
            except Exception: pass
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            try: shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            except Exception: pass
            rec['snap_lines']=len(snap['copper']['lines']); rec['snap_vias']=len(snap['copper']['vias']); rec['snap_comps']=len(snap['components'])
            rec['poured']=[(p.get('net'),p.get('layer'),len(p.get('fills') or [])) for p in (snap.get('poured') or [])]
    return rec

if __name__=='__main__':
    boards=sys.argv[1:] or ['B03-2_MEMORY']
    out={}
    for b in boards:
        r=inspect(b)
        out[b]=r
        print('== %s ready=%s counts=%s conn=%s lines=%s vias=%s pours=%s'%(b,r.get('ready'),r.get('counts'),r.get('conn_nets'),r.get('snap_lines'),r.get('snap_vias'),r.get('poured')),flush=True)
        for v in (r.get('violations') or [])[:14]:
            print('  ',v.get('rule'),'|',v.get('net'),'|',v.get('objs'),'|',str(v.get('message'))[:130],flush=True)
    fn='.work_route_20261205/bridge/DAY_next_inspect_%s.json'%time.strftime('%H%M%S')
    json.dump(out,open(fn,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('saved',fn)
