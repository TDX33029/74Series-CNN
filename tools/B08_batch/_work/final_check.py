#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对导出产物 + LED 节距模板判定。"""
import os, json, glob, collections

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
TOOLS = os.path.join(ROOT, 'tools')

BOARDS = [
    ('B08', 'B08-1_FC1'), ('B08', 'B08-2_FC1'), ('B08', 'B08-3_FC1'),
    ('B08', 'B08-4_FC1'), ('B08', 'B08-5_FC1'), ('B08', 'B08-6_FC1'),
    ('B09', 'B09-1_FC2'), ('B09', 'B09-2_FC2'), ('B09', 'B09-3_FC2'),
    ('B09', 'B09-4_FC2'), ('B09', 'B09-5_FC2'), ('B09', 'B09-6_FC2'),
    ('B10', 'B10-1_ARGMAX'), ('B10', 'B10-2_ARGMAX'),
    ('B11', 'B11-1_BUSFAB'), ('B11', 'B11-2_BUSFAB'),
    ('B12', 'B12-1_HOSTIO'), ('B12', 'B12-2_HOSTIO'), ('B12', 'B12-3_HOSTIO'),
    ('B13', 'B13_LUT_REF'),
]

def classify(des):
    for p in ('LED', 'RP', 'R', 'Q', 'J', 'U'):
        if des.startswith(p):
            return p
    return 'OTHER'

def led_pitch(comps):
    leds = [c for c in comps if c.get('des', '').startswith('LED')]
    ys = sorted(set(round(c['y'], 1) for c in leds if c.get('y') is not None))
    xs = collections.Counter(round(c['x'], 0) for c in leds if c.get('x') is not None)
    gaps = collections.Counter(round(ys[i+1]-ys[i], 1) for i in range(len(ys)-1))
    return len(leds), len(xs), gaps

rows = []
for grp, b in BOARDS:
    d = os.path.join(TOOLS, f'{grp}_batch', 'data')
    bj = os.path.join(d, f'{b}_board.json')
    bl = os.path.join(d, f'{b}_baseline.txt')
    nl = os.path.join(d, f'{b}_netlist')
    ok = os.path.exists(bj) and os.path.exists(bl) and os.path.isdir(nl)
    data = json.load(open(bj, encoding='utf-8'))
    comps = data.get('comps', [])
    cnt = collections.Counter(classify(c.get('des','')) for c in comps)
    nPads = data.get('nPads')
    nPins = sum(len(c.get('pins',[])) for c in comps)
    outline = data.get('outline', [])
    nled, nxcol, gaps = led_pitch(comps)
    # 模板判定: 21模板 主距122/跨组192; 32模板 主距95/跨组165
    top = gaps.most_common(3)
    if nled == 21:
        tmpl = '21(122/192)'
    elif nled == 32:
        tmpl = '32(95/165)'
    else:
        tmpl = f'非标准(实测{top})'
    rows.append(dict(board=b, ok=ok, n=len(comps), pads=nPads, pins=nPins,
                     U=cnt['U'], LED=cnt['LED'], Q=cnt['Q'], R=cnt['R'], RP=cnt['RP'], J=cnt['J'],
                     OTHER=cnt['OTHER'], net=len(glob.glob(os.path.join(nl,'*.net'))),
                     outline=len(outline), uuid=data.get('doc',{}).get('uuid'),
                     tmpl=tmpl, xcol=nxcol, gaps=dict(gaps)))

json.dump(rows, open(os.path.join(os.path.dirname(__file__), 'final_rows.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

print(f'{"板名":<16}{"OK":<4}{"器件":>5}{"焊盘":>6}{"pins":>6}{"U":>4}{"LED":>5}{"Q":>4}{"R":>4}{"RP":>4}{"J":>3}{"net":>4}{"框":>3}  节距模板')
for r in rows:
    print(f'{r["board"]:<16}{"Y" if r["ok"] else "N":<4}{r["n"]:>5}{r["pads"]:>6}{r["pins"]:>6}'
          f'{r["U"]:>4}{r["LED"]:>5}{r["Q"]:>4}{r["R"]:>4}{r["RP"]:>4}{r["J"]:>3}{r["net"]:>4}{r["outline"]:>3}  {r["tmpl"]}')
print(f'\n总计 {len(rows)} 板, 产物齐全 {sum(1 for r in rows if r["ok"])} 板')
print('异常项:')
for r in rows:
    msgs=[]
    if r['LED'] != 21 and r['LED'] != 32: msgs.append(f'LED={r["LED"]}(非21/32)')
    if r['J'] == 0: msgs.append('无J排针')
    if r['OTHER']: msgs.append(f'OTHER={r["OTHER"]}')
    if not r['ok']: msgs.append('产物缺失')
    if msgs: print(' ', r['board'], '; '.join(msgs))
