#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对固定对象(排针J/板框/LED/Q/R/RP)在 sim_dump 中与原始 board 完全一致。"""
import json,sys,re

a=json.load(open(sys.argv[1],encoding='utf-8'))   # original board
b=json.load(open(sys.argv[2],encoding='utf-8'))   # sim dump
layout=json.load(open(sys.argv[3],encoding='utf-8'))

def key(c):return c['des']
A={c['des']:c for c in a['comps']}
B={c['des']:c for c in b['comps']}

def is_fixed(des):
    if des.startswith('J'):return True
    if des.upper().startswith('LED'):return True
    if re.match(r'^(Q|R|RP)\d',des):return True
    return False

print('=== 固定对象核对 ===')
bad=[]
fixed_des=[d for d in A if is_fixed(d)]
for d in sorted(fixed_des):
    ca,cb=A[d],B[d]
    fields=['x','y','rot','layer','fp']
    for f in fields:
        if ca.get(f)!=cb.get(f):bad.append(f'{d}.{f}: {ca.get(f)} -> {cb.get(f)}')
    pa=[(p['x'],p['y'],p.get('rot'),p.get('pad'),p.get('net')) for p in ca['pins']]
    pb=[(p['x'],p['y'],p.get('rot'),p.get('pad'),p.get('net')) for p in cb['pins']]
    if pa!=pb:bad.append(f'{d}.pins changed')
print(f'固定对象数量: {len(fixed_des)} (J/LED/Q/R/RP)')
print('  差异:',bad if bad else '无 — 全部逐项一致')

print('\n=== 板框 polygon(layer11) 核对 ===')
oa=a.get('outline',[]);ob=b.get('outline',[])
print('  原始:',oa)
print('  新值:',ob)
if oa!=ob:bad.append('outline changed')

print('\n=== layout.json 内容核对 ===')
nonU=[d for d in layout if not d.startswith('U')]
print(f'  layout 条目数={len(layout)}, 非U条目={nonU}')
if nonU:bad.append('layout contains non-U')
missing=[d for d in layout if d not in A]
if missing:bad.append(f'layout unknown des {missing}')

print('\n=== 结论 ===')
print('PASS — 固定对象(排针J/板框/LED/Q/R/RP)全部未变更' if not bad else 'FAIL: '+'; '.join(bad))
sys.exit(1 if bad else 0)
