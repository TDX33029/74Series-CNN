#!/usr/bin/env python3
"""在pack_y已生成的y槽位上，对同封装列用匈牙利算法重排芯片，最小化排针偏差。
保持槽位集合不变 => 跨列几何不变；逐列验证 check_all_overlap 冲突数不增。
"""
import json, re, collections, sys, subprocess, os

BOARD='tools/B04_batch/data/B04-2_CONV1_board.json'
LAY='tools/B04_batch/plans/B04-2_CONV1/layout.json'
DUMP='tools/B04_batch/plans/B04-2_CONV1/sim_dump.json'
from scipy.optimize import linear_sum_assignment

d=json.load(open(BOARD,encoding='utf-8'))
lay=json.load(open(LAY,encoding='utf-8'))
by={c['des']:c for c in d['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
def ideal(des):
    ns=set(p['net'] for p in by[des]['pins'] if p['net'] in net_y)
    return sum(net_y[n] for n in ns)/len(ns) if ns else None

cols=collections.defaultdict(list)
for des,v in lay.items(): cols[round(v['x'])].append(des)

def model_conflicts(layout):
    json.dump(layout,open(LAY,'w',encoding='utf-8'),indent=1)
    subprocess.run([sys.executable,'-I','tools/layout_tools/make_layout_dump.py',BOARD,LAY,DUMP],
                   stdout=subprocess.DEVNULL,check=True)
    env=dict(os.environ);env['PYTHONIOENCODING']='utf-8'
    r=subprocess.run([sys.executable,'-I','tools/layout_tools/check_all_overlap.py',DUMP],
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    return 0 if r.returncode==0 else 999

base=model_conflicts(lay)
print('base conflicts',base)
for cx,members in cols.items():
    # 仅同 footprint 的列可安全交换槽位
    fps={by[m]['fp'] for m in members}
    if len(fps)>1:
        print('skip mixed column',cx)
        continue
    slots=sorted([lay[m]['y'] for m in members],reverse=True)
    C=[[abs(sl-ideal(m)) if ideal(m) is not None else 1e7 for sl in slots] for m in members]
    ri,ci=linear_sum_assignment(C)
    newmap={members[rr]:slots[cc] for rr,cc in zip(ri,ci)}
    trial=json.loads(json.dumps(lay))
    for m in members: trial[m]['y']=newmap[m]
    c=model_conflicts(trial)
    if c<=base:
        lay=trial;base=c
        print('col',cx,'improved assignment, conflicts',base)
    else:
        model_conflicts(lay)
        print('col',cx,'keep old (trial conflicts',c,')')

json.dump(lay,open(LAY,'w',encoding='utf-8'),indent=1)
subprocess.run([sys.executable,'-I','tools/layout_tools/make_layout_dump.py',BOARD,LAY,DUMP],
               stdout=subprocess.DEVNULL,check=True)
print('final conflicts',base,'wrote',LAY)
