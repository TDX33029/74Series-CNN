#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b5 离线单网空板探针：用route_board --only对5失败网逐个在空种子上试布。
只读盘面: 以种子计划(seed.json)为空基, 仅验证几何可达性(非写入)。"""
import json, os, subprocess, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
board='B08A_FC1_b5'
seed='.work_route_20261205/out_all/%s/seed.json'%board
nets=['DATA0','/B08_S09_FC1/FC_BM9','/B08_S09_FC1/FC_BM7','/B08_S09_FC1/FC_BM5','/B08_S09_FC1/FC_SHIFT_EN']
for net in nets:
    od='.work_route_20261205/bridge/b08b5_probe_%s'%net.replace('/','_').replace('.','_')
    os.makedirs(od,exist_ok=True)
    cmd=['python','-I','.work_b05r_route_20261202/route_board.py','--board',board,'--seed',seed,'--only',net,'--out',od,'--time','600']
    env=dict(os.environ); env['MSYS_NO_PATHCONV']='1'; env['ROUTE_W']='2.0'; env['ROUTE_ORDER']='short'
    t0=time.time()
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=700,env=env)
        tail=(r.stdout or '')[-600:]+(r.stderr or '')[-200:]
        print('=== %s rc=%d %.0fs ==='%(net,r.returncode,time.time()-t0))
        print(tail)
    except subprocess.TimeoutExpired as e:
        print('=== %s TIMEOUT %.0fs ==='%(net,time.time()-t0))
