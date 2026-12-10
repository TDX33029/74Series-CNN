#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, subprocess
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'
sys.path.insert(0,ROOT+'/work')
import importlib.util
spec=importlib.util.spec_from_file_location('res_all', ROOT+'/work/res_all.py'); RA=importlib.util.module_from_spec(spec); spec.loader.exec_module(RA)
with eda_lock(timeout=1800, tag='B06b3-u8079c-prep'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    import time; time.sleep(3); PF.open_doc_api(pcb,win)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
    print('snap fresh lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
out=f'.work_route_20261205/out_all/{board}'
dump=json.load(open(f'.work_route_20261205/dumps_now/{board}.json',encoding='utf-8'))
sl=RA._fix_slivers(dump); dy=RA._norm_y(dump); dump['_norm']={'dy':dy}
json.dump(dump,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
seed=RA.seed_from_dump(dump)
json.dump(seed,open(f'{out}/seed_cur3.json','w',encoding='utf-8'),ensure_ascii=False)
print('seed nets',len(seed))
env=dict(os.environ,MSYS_NO_PATHCONV='1',PYTHONIOENCODING='utf-8',ROUTE_W='2.0',ROUTE_ORDER='short',ROUTE_STEP='11',ROUTE_MAX_EXPAND='8000000',ROUTE_VIA_PAD_INFLATE='18',ROUTE_PAD_INFLATE='9.5')
log=open(f'{out}/route_u8079c_20261210.log','w',encoding='utf-8')
cmd=[sys.executable,'-I','.work_b04r_route_20261202/scripts/router_neg18.py','--model',f'.work_route_20261205/dumps_now/{board}.json','--seed',f'{out}/seed_cur3.json','--only',f'{out}/only_u8079.json','--no-rip','--iters','4','--time','1800','--out',f'{out}/plan_u8079c.json','--report',f'{out}/rep_u8079c.json']
p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT)
print('pid',p.pid)
