#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7导入缺失器件: 快照备份 -> import-changes -> 复核器件数/位号 -> 存盘dump。持edalock。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b7'
MISSING=['LEDP1','LED_ACC14','LED_ACC17','LED_ACC24','LED_ADD_SEL0_B5','LED_ADD_SEL1_B5','LED_MEM_STAT_NWE','LED_OC_EN','LED_OC_PE_N','LED_REQ_QSTB','LED_SP_LAST','LED_SP_LAST_LO_N','Q21030_B5','Q21033_B5','Q21040','Q21041','Q21043','Q21044','Q21045','Q21046','Q21047','Q21051','Q21052','R1','R3','R31059_B5','R31060_B5','R31065_B5','R31066_B5','R31079','R31080','R31081','R31083','R31084','R31085','R31086','R31087','R31088','R31089','R31090','R31091','R31098','R31099','R31100','R31101','U8013','U8014','U8015','U8156']
rec={'board':board}
with eda_lock(timeout=3600, tag='B06b7-import'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,'proj',proj[:8],'pcb',pcb,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready before',n,flush=True)
    snap0=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S')
    shutil.copy(f'.work_route_20261205/dumps_now/{board}.json',f'.work_route_20261205/dumps_now/{board}.json.bak_import_{ts}')
    json.dump(snap0,open(f'.work_route_20261205/bridge/B06b7_snap_before_import.json','w',encoding='utf-8'),ensure_ascii=False)
    before={c.get('designator') for c in snap0['components']}
    print('before comps',len(before),flush=True)
    rc,so=PF.call(['pcb','import-changes','--schematic','02f959cb9c2e5be4']+base,1800)
    print('import rc',rc,flush=True); print((so or '')[-1200:],flush=True)
    rec['import_rc']=rc; rec['import_tail']=(so or '')[-2000:]
    PF.call(['doc','reload','--doc',pcb,'--window',win],900)
    PF.open_doc_api(pcb,win)
    n2=PF.ready(base,pcb,proj,win); print('ready after',n2,flush=True)
    snap=PF.snapshot(base)
    after={c.get('designator') for c in snap['components']}
    print('after comps',len(after),'added:',sorted(after-before),flush=True)
    print('still missing:',[d for d in MISSING if d not in after],flush=True)
    print('lost (before-after):',sorted(before-after),flush=True)
    rec['before']=len(before); rec['after']=len(after); rec['added']=sorted(after-before); rec['lost']=sorted(before-after)
    print('save_ok',PF.save_ok(base),flush=True)
    json.dump(snap,open('.work_route_20261205/bridge/B06b7_snap_after_import.json','w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open('.work_route_20261205/bridge/B06b7_import_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
