#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-5/B12-2 只读定性：残网对象 + 对应焊盘/孔位/同层出路探针。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
def load(board):
    snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board,encoding='utf-8'))
    return snap

def analyze(board):
    print('==== %s ===='%board)
    snap=load(board)
    print('comps',len(snap['components']),'lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']))
    # GND/+VLED/+5V 焊盘清单(L1/L2 with pads) 找目标 designator 模式
    return snap

for b in ['B03-5_MEMORY','B12-2_HOSTIO']:
    snap=analyze(b)
    # 先列所有 +VLED / GND 焊盘 (designator + pin + 坐标 + layer)
    rows=[]
    for c in snap['components']:
        for p in (c.get('pads') or []):
            net=p.get('net') or ''
            if net in ('+VLED','GND','+5V'):
                rows.append((c.get('designator'),p.get('pin'),net,p.get('layer'),float(p['x']),float(p['y'])))
    print('power pads total',len(rows))
    from collections import Counter
    print(Counter(r[2] for r in rows))
    for r in rows[:40]: print('  ',r)
    # 全部 GND/+VLED vias 坐标(供最近孔)
    vlist=[]
    for v in snap['copper']['vias']:
        n=v.get('net') or ''
        if n in ('+VLED','GND','+5V'): vlist.append((n,float(v['x']),float(v['y'])))
    print('power vias',len(vlist))
