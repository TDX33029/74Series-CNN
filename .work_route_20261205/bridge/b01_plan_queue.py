#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 逐簇规划队列（离线串行）：按已定性簇表逐个跑 b01_bfs45.py（自动入模）。
簇表：起点坐标/层来自 DRC 明细与链分析；焊盘环起点用环点（距焊盘中心 26mil 方向朝主条目侧）。
"""
import subprocess, sys, os
ROOT='D:/Document/tempPrj/74Series-CNN'
CLUSTERS=[
 # +5V 三焊盘孤岛（TH 焊盘，L2/L16 都可出发；环点取焊盘南侧 26mil）
 ('p5v1026','+5V',3359,-2149,2,(2800,3930,-2600,-1400)),
 ('p5v1025','+5V',3359,-1010,2,(2800,3930,-2400,-400)),
 ('p5v1024','+5V',3359,-73,2,(2800,3930,-1200,200)),
 # +VLED LED 列（R1003 等焊盘在 L2，环点北侧）
 ('vled_r1003','+VLED',3143,-2435,2,(2600,3800,-2800,-1800)),
 ('vled_de37','+VLED',3143,-2462,18,(2600,3800,-2800,-1800)),
 ('vled_mid','+VLED',3143,-1738,1,(2600,3800,-2600,-1000)),
 ('vled_low','+VLED',3141,-838,18,(2600,3800,-1600,-200)),
 # GND 两线链 + 两焊盘
 ('gnd44cd','GND',3546,-422,1,(2800,3930,-1200,200)),
 ('gndfa08','GND',3510,-1668,1,(2800,3930,-2400,-1000)),
 ('gnd0fe4','GND',2877,-814,15,(2000,3600,-1800,-200)),
]
for (lab,net,sx,sy,slay,box) in CLUSTERS:
    b='%d,%d,%d,%d'%box
    env=dict(os.environ); env['MSYS_NO_PATHCONV']='1'; env['PYTHONIOENCODING']='utf-8'; env['SLAYONLY']='1'
    print('=== %s %s (%s,%s) L%d box=%s'%(lab,net,sx,sy,slay,b),flush=True)
    r=subprocess.run(['python','-I','.work_route_20261205/bridge/b01_bfs45.py',net,lab,str(sx),str(sy),str(slay),b],capture_output=True,text=True,env=env,cwd=ROOT)
    print(r.stdout[-1200:])
    if r.returncode!=0: print('  !! rc=%d %s'%(r.returncode,(r.stderr or '')[-400:]))
