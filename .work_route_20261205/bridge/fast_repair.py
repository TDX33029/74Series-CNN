#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速定点补布（用户口径：一块板不许烧30分钟）。
用法: python fast_repair.py <board> <seed_plan> <net1,net2,...>
策略（硬时限）:
 1) 无rip直通 240s(--no-rip, iters2): 通则verify->打印可写网
 2) rip-any 300s(--rip-max 8, iters2): 通则verify
 每阶段结束立即打印进度+结果, 单板总时限约10分钟封顶, 超时即残网登记跳过。
 本脚本只离线规划+复算, 不写EDA。"""
import json, os, subprocess, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
board=sys.argv[1]; seed=sys.argv[2]; nets=sys.argv[3].split(',')
od='.work_route_20261205/bridge/fast_%s'%board.replace('/','_'); os.makedirs(od,exist_ok=True)
onlyf=os.path.join(od,'only.json'); json.dump(nets,open(onlyf,'w'))
env=dict(os.environ); env['MSYS_NO_PATHCONV']='1'; env['ROUTE_W']='2.0'; env['ROUTE_ORDER']='short'; env['PYTHONIOENCODING']='utf-8'
def run_router(tag,extra,tsec):
    outp=os.path.join(od,'plan_%s.json'%tag); rep=os.path.join(od,'rep_%s.json'%tag)
    cmd=['python','-I','.work_b04r_route_20261202/scripts/router_neg18.py',
         '--model','.work_route_20261205/dumps_now/%s.json'%board,
         '--seed',seed,'--only',onlyf,'--time',str(tsec),'--out',outp,'--report',rep]+extra
    print('[%s] 启动 %s (时限%ds)...'%(time.strftime('%H:%M:%S'),tag,tsec),flush=True)
    t0=time.time()
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=tsec+120,env=env)
    except subprocess.TimeoutExpired:
        print('[%s] %s 超时被掐 (%.0fs)'%(time.strftime('%H:%M:%S'),tag,time.time()-t0),flush=True); return None
    open(os.path.join(od,'stdout_%s.txt'%tag),'w',encoding='utf-8').write((r.stdout or '')+(r.stderr or ''))
    print('[%s] %s rc=%d %.0fs'%(time.strftime('%H:%M:%S'),tag,r.returncode,time.time()-t0),flush=True)
    print((r.stdout or '')[-500:],flush=True)
    if not os.path.exists(outp): return None
    d=json.load(open(outp,encoding='utf-8'))
    fl=[v.get('net') for v in d if isinstance(v,dict) and v.get('failed')]
    print('[%s] nets=%d failed=%d %s'%(tag,len(d),len(fl),fl),flush=True)
    return outp
def verify(planp,tag):
    outp=os.path.join(od,'ver_%s.json'%tag)
    r=subprocess.run(['python','-I','.work_b04r_route_20261202/scripts/verify_plan.py','--dump','.work_route_20261205/dumps_now/%s.json'%board,'--plan',planp,'--out',outp],capture_output=True,text=True,timeout=600,env=env)
    v=json.load(open(outp,encoding='utf-8')) if os.path.exists(outp) else {}
    errs=v.get('errors') or []
    print('[verify %s] errors=%d failed=%s'%(tag,len(errs),v.get('failed')),flush=True)
    if errs: print('  ',errs[:3],flush=True)
    return len(errs)==0
p1=run_router('norip',['--no-rip','--iters','2'],240)
if p1 and verify(p1,'norip'):
    print('RESULT norip 可写: %s'%p1,flush=True); sys.exit(0)
p2=run_router('rip16',['--rip-any','--rip-max','16','--iters','2'],300)
if p2 and verify(p2,'rip16'):
    print('RESULT rip16 可写: %s'%p2,flush=True); sys.exit(0)
print('RESULT 两档均未达可写(errors!=0或未布通), 按难网登记跳过 F2',flush=True)
