#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量提取剩余仅电源板现场快照+DRC（串行、持edalock、只读）。落盘 bridge/<board>_snap_now.json + _disc_now.json。"""
import json, os, sys, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,os.path.join(ROOT,'work')); sys.path.insert(0,os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARDS=['B09A_FC2_b4','B03-8_MEMORY','B11-2_BUSFAB','B03-2_MEMORY','B03-3_MEMORY','B03-5_MEMORY','B12-2_HOSTIO','B03-6_MEMORY','B03-4_MEMORY','B03-7_MEMORY','B04R_CONV1-8','B12-3_HOSTIO','B06A_CONV2_b2','B01_SUPERVISOR','B13_LUT_REF']
def log(s): print('[%s] %s'%(time.strftime('%H:%M:%S'),s),flush=True)
with eda_lock(timeout=7200,tag='batch-extract'):
    for b in BOARDS:
        try:
            proj,pcb=PF.resolve(b); win=PF.window()
            base=['--doc',pcb,'--project',proj,'--window',win]
            rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
            n=PF.ready(base,pcb,proj,win)
            dn=PF.drc_run(base)
            res=dn.get('result') if isinstance(dn,dict) else None
            counts=(res.get('counts') if isinstance(res,dict) else None) or (dn.get('counts') if isinstance(dn,dict) else None) or {}
            snap=PF.snapshot(base)
            json.dump(snap,open('.work_route_20261205/bridge/%s_snap_now.json'%b,'w',encoding='utf-8'),ensure_ascii=False)
            json.dump(dn,open('.work_route_20261205/bridge/%s_disc_now.json'%b,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
            log('%s ready=%s counts=%s'%(b,n,counts))
        except Exception as e:
            log('%s EXC %s'%(b,e))
print('EXTRACT_DONE')
