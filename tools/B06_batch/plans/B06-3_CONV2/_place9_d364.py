#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""9列精确焊盘锚定布局: X0=387, 间距375, 相邻列首片焊盘y相位差50mil。
使用 _opt_debug.json 的最佳列分配, 重新按焊盘锚点放置, 生成 layout.json。
"""
import json, re, collections, sys

ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
MEAS=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_measure.json'
DBG=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_opt_debug.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'

b=json.load(open(BOARD,encoding='utf-8'))
meas=json.load(open(MEAS,encoding='utf-8'))
dbg=json.load(open(DBG,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}

X0, DX = 387.0, 364.0
COLX=[X0+i*DX for i in range(9)]
YTOP, YBOT = -11.8, -3216.55   # 焊盘外沿允许的上下边界
CLEAR_MARGIN = 2.0

def pr(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

def pad_offsets(d):
    """相对芯片中心的焊盘 y 偏移列表(取实际 pin 中心)"""
    c=comps[d]
    return sorted([p['y']-c['y'] for p in c['pins']])

def place_col(seq, ypad_top):
    """seq: 从上到下的 des 列表; ypad_top: 首片最上焊盘中心的目标 y。
    返回 {des:y_center}, gaps"""
    pos={}; gaps=[]
    # 首片: 最上焊盘中心 = ypad_top
    d0=seq[0]; offs=pad_offsets(d0); r0=max(pr(p) for p in comps[d0]['pins'])
    top_off=offs[-1]  # 最大 y 偏移(最上焊盘中心)
    y0=ypad_top-top_off
    pos[d0]=y0
    prev=d0; prevy=y0
    for d in seq[1:]:
        # 本体间隙 GAP_BODY: 中心距 = half(prev)+half(cur)+GAP_BODY
        import re as _re
        def half_of(x):
            m=_re.search(r'L([\d.]+)',comps[x]['fp'])
            return float(m.group(1))*1000/25.4/2
        GAP_BODY=8.0
        y=prevy-(half_of(prev)+half_of(d)+GAP_BODY)
        pos[d]=y
        gaps.append((prevy-half_of(prev))-(y+half_of(d)))
        prev=d; prevy=y
    return pos,gaps

def check_bounds(pos,seq):
    for d in seq:
        y=pos[d]
        offs=pad_offsets(d)
        r=max(pr(p) for p in comps[d]['pins'])
        if y+offs[-1]+r > YTOP+1.0: return False,d,'top',y+offs[-1]+r
        if y+offs[0]-r < YBOT-1.0: return False,d,'bot',y+offs[0]-r
    return True,None,None,None

def shift_col(pos,seq,dy):
    return {d:pos[d]+dy for d in seq}

def main():
    cols=dbg['cols']  # des 列表
    YPAD3, YPAD4 = -60.0, -110.0   # 相位差 50
    layout={}
    report={}
    for ci,seq in enumerate(cols):
        ypad=YPAD3 if len(seq)==3 else YPAD4
        pos,gaps=place_col(seq,ypad)
        ok,d,side,val=check_bounds(pos,seq)
        if not ok:
            print(f'列{ci} 越界 {d} {side} val={val:.1f}, 调整')
            # 计算需要移动量
            if side=='top': dy=YTOP+1.0-val
            else: dy=YBOT-1.0-val
            pos=shift_col(pos,seq,dy)
            ok2,d2,s2,v2=check_bounds(pos,seq)
            print('  调整后',ok2,d2,s2,round(v2,1) if v2 else None)
        report[ci]=dict(seq=seq,ypad=ypad,gaps=gaps,ok=ok)
        for d in seq:
            layout[d]={'x':round(COLX[ci],2),'y':round(pos[d],2),'rot':90,'layer':1}
        print(f'列{ci} x={COLX[ci]:.0f} n={len(seq)} ypad={ypad} gaps={[round(g,1) for g in gaps]} ok={ok}')
    json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump(report,open(ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_place_report.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)

if __name__=='__main__':main()
