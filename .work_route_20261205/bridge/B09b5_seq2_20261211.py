#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, subprocess
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
b='B09A_FC2_b5'; out=f'.work_route_20261205/out_all/{b}'
nets=['/B09_S09_FC2/FC_SUM0','/B09_S09_FC2/FC_SUM2','/B09_S09_FC2/FC_SUM6','/B09_S17_FC2/FC_RQ_BYTE3','FC2_ACC1','FC2_ACC6']
env=dict(os.environ,MSYS_NO_PATHCONV='1',PYTHONIOENCODING='utf-8',ROUTE_W='2.0',ROUTE_ORDER='short',ROUTE_STEP='11',ROUTE_MAX_EXPAND='8000000',ROUTE_VIA_PAD_INFLATE='18',ROUTE_PAD_INFLATE='9.5')
for net in nets:
    json.dump([net],open(f'{out}/only_one.json','w',encoding='utf-8'))
    log=open(f'{out}/route_one_{net.replace("/","_")}.log','w',encoding='utf-8')
    cmd=[sys.executable,'-I','.work_b04r_route_20261202/scripts/router_neg18.py','--model',f'.work_route_20261205/dumps_now/{b}.json','--seed',f'{out}/seed_cur.json','--only',f'{out}/only_one.json','--no-rip','--iters','3','--time','900','--out',f'{out}/plan_one_{net.replace("/","_")}.json','--report',f'{out}/rep_one_{net.replace("/","_")}.json']
    r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=1200)
    log.close()
    try:
        plan=json.load(open(f'{out}/plan_one_{net.replace("/","_")}.json',encoding='utf-8'))
        e=[x for x in plan if x.get('net')==net][0]
        print(net,'failed',e.get('failed'),'lines',len(e.get('lines') or []),'vias',len(e.get('vias') or []),flush=True)
    except Exception as ex:
        print(net,'ERR',ex,flush=True)
print('DONE')
