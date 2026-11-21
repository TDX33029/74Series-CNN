#!/usr/bin/env python3
"""固定对象核对: board.json vs sim_dump.json 逐项比对 J/LED/Q/R/RP 与板框polygon。"""
import json,sys
b=json.load(open(sys.argv[1],encoding='utf-8'))
s=json.load(open(sys.argv[2],encoding='utf-8'))
def key(c):return (c.get('des'),c.get('x'),c.get('y'),c.get('rot'),c.get('layer'),c.get('fp'))
def fixed(comps):
    return {c['des']:key(c) for c in comps if c.get('des') and not c['des'].startswith('U')}
B,S=fixed(b['comps']),fixed(s['comps'])
print(f'固定器件数 board={len(B)} dump={len(S)}')
diff=0
for des in sorted(set(B)|set(S)):
    if B.get(des)!=S.get(des):
        diff+=1;print('  差异',des,B.get(des),'->',S.get(des))
print(f'固定器件(J/LED/Q/R/RP)逐项差异数 = {diff}')
# 板框polygon
def outlines(d):return [tuple(o.get('polygon') or []) for o in d.get('outline',[]) if o.get('polygon')]
ob,os=outlines(b),outlines(s)
od=0 if ob==os else 1
print(f'板框outline polygon差异数 = {od}')
print(f'固定对象总差异数 = {diff+od}')
sys.exit(1 if (diff or od) else 0)
