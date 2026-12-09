#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b6 定点补布（离线）：seed=cloud_v2 plan_final, only=2失败网(DATA5,C2_SHIFT_EN), rip-any16 time1800+verify。只读盘面。"""
import json, os, subprocess, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
board='B06A_CONV2_b6'
od='.work_route_20261205/bridge/b06b6_repair_out'; os.makedirs(od,exist_ok=True)
onlyf=os.path.join(od,'only2.json')
json.dump(['DATA5','/B06_S08_CONV2/C2_SHIFT_EN'],open(onlyf,'w'))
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
print((r.stdout or '')[-1200:])
try:
    d=json.load(open(os.path.join(od,'plan_repair.json'),encoding='utf-8'))
    fl=[v.get('net') for v in d if isinstance(v,dict) and v.get('failed')]
    print('plan nets=%d failed=%d %s'%(len(d),len(fl),fl))
except Exception as e: print('plan ERR',repr(e)[:200])
# verify
r2=subprocess.run(['python','-I','.work_b04r_route_20261202/scripts/verify_plan.py','--dump','.work_route_20261205/dumps_now/%s.json'%board,'--plan',os.path.join(od,'plan_repair.json'),'--out',os.path.join(od,'ver_repair.json')],capture_output=True,text=True,timeout=600,env=env)
print('verify rc=%d'%(r2.returncode))
try:
    v=json.load(open(os.path.join(od,'ver_repair.json'),encoding='utf-8'))
    print('verify errors=%d failed=%s'%(len(v.get('errors') or []),v.get('failed')))
    print((v.get('errors') or [])[:6])
except Exception as e: print('ver ERR',repr(e)[:200])
