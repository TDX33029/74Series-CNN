#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线规划队列（纯离线、并发<=5、每板一个 gen_bfs 子进程；不碰 EDA）。"""
import subprocess, sys, os, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
BOARDS=['B09A_FC2_b4','B03-8_MEMORY','B11-2_BUSFAB','B03-2_MEMORY','B03-3_MEMORY','B03-5_MEMORY','B12-2_HOSTIO','B03-6_MEMORY','B03-4_MEMORY','B03-7_MEMORY','B04R_CONV1-8','B12-3_HOSTIO','B06A_CONV2_b2','B01_SUPERVISOR','B13_LUT_REF']
MAXP=5
procs={}
idx=0
def log(s): print('[%s] %s'%(time.strftime('%H:%M:%S'),s),flush=True)
while idx<len(BOARDS) or procs:
    while idx<len(BOARDS) and len(procs)<MAXP:
        b=BOARDS[idx]; idx+=1
        logpath='.work_route_20261205/bridge/%s_bfs.log'%b
        f=open(logpath,'w',encoding='utf-8')
        p=subprocess.Popen([sys.executable,'.work_route_20261205/bridge/gen_bfs.py',b],stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'MSYS_NO_PATHCONV':'1'})
        procs[b]=(p,f); log('spawn %s pid=%d (%d/%d)'%(b,p.pid,len(procs)+1,MAXP))
    time.sleep(5)
    for b in list(procs):
        p,f=procs[b]
        if p.poll() is not None:
            f.close(); log('done %s rc=%d'%(b,p.returncode)); del procs[b]
log('PLAN_QUEUE_DONE')
