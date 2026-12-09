#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量后台并发补布启动器(一次性): 每板一个独立子进程, 日志实时落盘, 不阻塞前台。
启动后立即返回pid清单。B06b6已在跑的由其原进程继续, 本启动器不重复起。
并发纪律: 离线规划<=5; 写板期<=1。本批纯离线, 不碰EDA。"""
import json, os, subprocess, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
JOBS=[
 ('B06A_CONV2_b5','cloud_v2/out_v2',['DATA1','LEDPWR_A']),
 ('B10A_ARGMAX_b1','cloud_v2b/out_v2',['AUTO_5N3615','AUTO_10N131','AUTO_5N3937',None]),
 ('B05A_POOL1_b4','cloud_v2/out_v2',['AUTO_5N2399','AUTO_5N2427','AUTO_5N2563']),
 ('B08A_FC1_b10','cloud_v2/out_v2',['/B08_S09_FC1/FC_MX1_1','/B08_S09_FC1/FC_MX1_5','/B08_S09_FC1/FC_BM2']),
 ('B07A_POOL2_b4','cloud_v2/out_v2',['AUTO_2N728','AUTO_2N752','AUTO_2N869',None]),
]
# B10b1/B07b4 的failed全集从计划文件实读补齐
def read_failed(planpath):
    d=json.load(open(planpath,encoding='utf-8'))
    return [v.get('net') for v in d if isinstance(v,dict) and v.get('failed')]
pids=[]
for (board,base,only) in JOBS:
    plan='.work_route_20261205/%s/%s/plan_final.json'%(base,board)
    if not os.path.exists(plan):
        print(board,'NO PLAN skip'); continue
    real=[n for n in read_failed(plan)]
    if not real:
        print(board,'no failed nets, skip'); continue
    od='.work_route_20261205/bridge/%s_repair_out'%board.replace('-','_')
    os.makedirs(od,exist_ok=True)
    onlyf=os.path.join(od,'only.json')
    json.dump(real,open(onlyf,'w',encoding='utf-8'))
    outf=os.path.join(od,'plan_repair.json'); repf=os.path.join(od,'rep_repair.json')
    if os.path.exists(outf):
        print(board,'already done, skip'); continue
    logf=os.path.join(od,'router_live.log')
    lf=open(logf,'w',encoding='utf-8')
    cmd=['python','-I','.work_b04r_route_20261202/scripts/router_neg18.py',
         '--model','.work_route_20261205/dumps_now/%s.json'%board,
         '--seed',plan,'--only',onlyf,'--rip-any','--rip-max','16','--iters','4','--time','1800',
         '--out',outf,'--report',repf]
    env=dict(os.environ); env['MSYS_NO_PATHCONV']='1'; env['ROUTE_W']='2.0'; env['ROUTE_ORDER']='short'; env['PYTHONIOENCODING']='utf-8'
    p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=ROOT)
    pids.append((board,p.pid,real))
    print(board,'pid=%d only=%s log=%s'%(p.pid,real,logf))
print('started',len(pids),'jobs')
json.dump([{'board':b,'pid':p,'only':o} for (b,p,o) in pids],open('.work_route_20261205/bridge/batch_repair_pids.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
