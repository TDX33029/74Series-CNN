#!/usr/bin/env python3
"""Construct B08-4_FC1 layout.json: 9-phase-aligned columns of U + stage B from v1."""
import json, sys

# Column assignment (big spread across even columns; 14-pin at bottom of col0/col5 with 50mil phase offset)
COLS=[
 ['U9133','U9142','U9143'],            # spacings 1000,950
 ['U9017','U9018','U9021','U9022'],    # 800x3
 ['U9004','U9035','U9036'],            # 900x2
 ['U9029','U9030','U9033','U9034'],    # 800x3
 ['U9009','U9001','U9006'],            # 900x2
 ['U9007','U9008','U9132','U9145'],    # 800,800,850
 ['U9010','U9011','U9025'],            # 900x2
 ['U9026','U9001x','U9084','U9109'],   # placeholder fixed below
 ['U9013','U9113','U9114'],            # 900x2
]
SPACS=[
 [1000.0,950.0],
 [800.0,800.0,800.0],
 [900.0,900.0],
 [800.0,800.0,800.0],
 [900.0,900.0],
 [800.0,800.0,850.0],
 [900.0,900.0],
 [800.0,800.0,800.0],
 [900.0,900.0],
]
# fix col7 assignment: W5.8 + PDIP16 + PDIP16 + W5.8
COLS[7]=['U9026','U9001','U9006','U9084']
# then col4 must not reuse U9001/U9006 -> use W5.8 U9011/U9025; col6 uses U9109/U9110; col8 U9113/U9114
COLS[4]=['U9009','U9011','U9025']
COLS[6]=['U9010','U9109','U9110']
# check assignment uses all 31
expected=set()
import re,json as jj
B=jj.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
for c in B['comps']:
    if c['des'].startswith('U'): expected.add(c['des'])
got=[d for col in COLS for d in col]
assert len(got)==31 and set(got)==expected, ('mismatch',set(got)^expected, len(got))

XS=[380.0,742.0,1104.0,1466.0,1828.0,2206.0,2584.0,2955.0,3326.0]
TOPS=[-865.0,-415.0,-865.0,-415.0,-865.0,-415.0,-865.0,-415.0,-865.0]

V1=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout_v1_failed.json',encoding='utf-8'))
out={k:dict(v) for k,v in V1.items() if not k.startswith('U')}
# shift Q/R/RP cluster right by 70 to make room for rightmost U column
for k,v in out.items():
    if k.startswith(('Q','R')) and k!='LEDP1' and k!='RP1':
        v['x']=round(v['x']+85.0,2)
# build U positions
for ci,col in enumerate(COLS):
    y=TOPS[ci]
    for k,d in enumerate(col):
        out[d]=dict(x=368.0 if d=='U9143' else XS[ci],y=round(y,2),rot=90,layer=1)
        if k<len(SPACS[ci]): y-=SPACS[ci][k]
assert len(out)==113, len(out)
outf='tools/B08_batch/plans/B08-4_FC1/layout.json'
json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',outf,'entries',len(out),'U',len([k for k in out if k.startswith('U')]))
for ci,col in enumerate(COLS):
    print('col%d x=%.0f'%(ci,XS[ci]), ' '.join('%s@%.0f'%(d,out[d]['y']) for d in col))
