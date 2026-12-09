#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b5 定点补布（离线）：seed=cloud_v2 plan_final, only=5失败网, rip-any rip-max16 time1800。只读盘面。"""
import json, os, subprocess, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
board='B08A_FC1_b5'
od='.work_route_20261205/bridge/b08b5_repair_out'; os.makedirs(od,exist_ok=True)
onlyf=os.path.join(od,'only5.json')
json.dump(['DATA0','/B08_S09_FC1/FC_BM9','/B08_S09_FC1/FC_BM7','/B08_S09_FC1/FC_BM5','/B08_S09_FC1/FC_SHIFT_EN'],open(onlyf,'w'))
cmd=['python','-I','.work_b04r_route_20261202/scripts/router_neg18.py',
     '--model','.work_route_20261205/dumps_now/%s.json'%board,
     '--seed','.work_route_20261205/cloud_v2/out_v2/%s/plan_final.json'%board,
     '--only',onlyf,'--rip-any','--rip-max','16','--iters','4','--time','1800',
     '--out',os.path.join(od,'plan_repair.json'),'--report',os.path.join(od,'rep_repair.json')]
env=dict(os.environ); env['MSYS_NO_PATHCONV']='1'; env['ROUTE_W']='2.0'; env['ROUTE_ORDER']='short'; env['PYTHONIOENCODING']='utf-8'
t0=time.time()
r=subprocess.run(cmd,capture_output=True,text=True,timeout=2000,env=env)
open(os.path.join(od,'router_stdout.txt'),'w',encoding='utf-8').write((r.stdout or '')+(r.stderr or ''))
print('rc=%d %.0fs'%(r.returncode,time.time()-t0))
print((r.stdout or '')[-1500:])
try:
    d=json.load(open(os.path.join(od,'plan_repair.json'),encoding='utf-8'))
    fl=[v.get('net') for v in d if isinstance(v,dict) and v.get('failed')]
    print('plan nets=%d failed=%d %s'%(len(d),len(fl),fl))
except Exception as e: print('plan read ERR',repr(e)[:200])
try:
    rep=json.load(open(os.path.join(od,'rep_repair.json'),encoding='utf-8'))
    print('report keys',list(rep.keys())[:10] if isinstance(rep,dict) else type(rep).__name__)
    print(str(rep)[:800])
except Exception as e: print('rep ERR',repr(e)[:200])
