#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""指定板新鲜原生DRC确认(只读): 断言锁定窗口上下文工程匹配后跑一次pcb drc。用法: EDA_WINDOW=<id> python confirm_drc_20261211.py <board>"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
with eda_lock(timeout=3600, tag='confirm-drc'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,'board',board,flush=True)
    rc,so=PF.call(['health'],120); d=PF.jl(so) or {}
    ws=d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    mine=[w for w in ws if w.get('windowId')==win]
    print('windows:',[(w.get('windowId'),(w.get('context') or {}).get('projectUuid')) for w in ws],flush=True)
    if not mine: print('ABORT window not in health'); sys.exit(2)
    ctx=(mine[0].get('context') or {}).get('projectUuid')
    if ctx!=proj:
        print('ctx proj != board proj, switching via project open on locked window',ctx,'->',proj,flush=True)
        PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        time.sleep(3); PF.open_doc_api(pcb,win)
    base=['--doc',pcb,'--project',proj,'--window',win]
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    PF.focus()
    rc,so=PF.call(['pcb','drc','--json','--timeout','900']+base,1200)
    d=PF.jl(so)
    print('drc rc',rc,'ok',PF.drc_ok(d),flush=True)
    if PF.drc_ok(d):
        res=d.get('result') or d
        print('counts',res.get('counts'),flush=True)
        json.dump(d,open(f'.work_route_20261205/bridge/{board}_confirm_drc_20261211.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('saved confirm json',flush=True)
    else:
        print('tail:',(so or '')[-500:],flush=True); sys.exit(1)
print('DONE')
