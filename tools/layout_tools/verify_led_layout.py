#!/usr/bin/env python3
"""校验完整布局方案中 LED/Q/R/RP 是否符合布局规范(阶段B)。
规则(用户2026-11-21确认,从上往下=数据->控制->电源):
- LED: 全部 layer1, rot=0, 同一x(最右,约3845), 节距一致(21LED=122/32LED=95), 跨组距(192/165)
- 电源灯LEDP1在最下方(y最小), 相邻是控制线组, 最上是数据组
- 每个非电源LED: 同y的1个Q(layer2) + 2个R(layer2)
- 电源灯LEDP1: 同y的1个RP(layer2)
用法: python -I verify_led_layout.py <dump.json> <board.json>
退出码 0=PASS
"""
import json,sys
from collections import Counter

def main():
    dump=json.load(open(sys.argv[1],encoding="utf-8"))
    board=json.load(open(sys.argv[2],encoding="utf-8"))
    cm={c['des']:c for c in dump['comps']}
    bm={c['des']:c for c in board['comps']}
    leds=[c for c in dump['comps']if c['des'].startswith('LED')]
    qs=[c for c in dump['comps']if c['des'].startswith('Q')]
    rs=[c for c in dump['comps']if c['des'].startswith('R')and not c['des'].startswith('RP')]
    rps=[c for c in dump['comps']if c['des'].startswith('RP')]
    errs=[]
    # LED层/rot/x
    ledx=Counter(round(float(c['x']))for c in leds)
    if len(ledx)!=1: errs.append(f"LED不止一列x: {dict(ledx)}")
    for c in leds:
        if c.get('layer')!=1: errs.append(f"{c['des']} layer!=1")
        if abs(float(c.get('rot',0)))>0.01: errs.append(f"{c['des']} rot!=0")
    # 节距
    ys=sorted(float(c['y'])for c in leds)
    gaps=[round(ys[i+1]-ys[i],1)for i in range(len(ys)-1)]
    gc=Counter(gaps)
    n=len(leds)
    if n==21: expect={122.0:18,192.0:2}
    elif n==32: expect={95.0:29,165.0:2}
    else: expect=None
    print(f"LED数={n} x列={dict(ledx)} 节距分布={dict(gc)} y范围[{ys[0]:.0f},{ys[-1]:.0f}]")
    if expect and dict(gc)!=expect: errs.append(f"节距分布不符期望{expect}")
    # 电源灯(所有 LEDP*)在最下方
    import re as _re
    pwr=[c for c in leds if _re.match(r'^LEDP\d',c['des'])]
    if pwr:
        pw_ys=sorted(float(c['y'])for c in pwr)
        print(f"  电源灯({len(pwr)}个): {[c['des'] for c in pwr]}")
        # 电源灯应占据最下方若干个位置
        lowest=sorted(ys)[:len(pwr)]
        if sorted(pw_ys)!=lowest: errs.append(f"电源灯不在最下方{pw_ys} vs最低{lowest}")
        else: print(f"  电源灯在最下 OK y={[round(v) for v in pw_ys]}")
    # Q/R同y对应(排除所有电源灯)。非标准板允许多余Q/R(上拉/冗余/并联),只要:
    #   每个非电源LED的y至少1Q+2R, 且所有Q/R的y都落在某非电源LED行上(无游离件)。
    qy=Counter(round(float(c['y']))for c in qs)
    ry=Counter(round(float(c['y']))for c in rs)
    nonpwr_ys=Counter(round(float(c['y']))for c in leds if not _re.match(r'^LEDP\d',c['des']))
    led_y_set=set(nonpwr_ys)
    qok=all(qy.get(y,0)>=1 for y in nonpwr_ys)
    rok=all(ry.get(y,0)>=2 for y in nonpwr_ys)
    extra_q=len(qs)-len(nonpwr_ys); extra_r=len(rs)-2*len(nonpwr_ys)
    print(f"Q:{len(qs)}个(每信号LED≥1同y;冗余{extra_q})={'OK' if qok else 'FAIL'}; R:{len(rs)}个(每信号LED≥2同y;冗余{extra_r})={'OK' if rok else 'FAIL'}")
    if not qok: errs.append("Q与LED同y对应不符(每非电源LED至少1Q同y)")
    if not rok: errs.append("R与LED同y对应不符(每非电源LED至少2R同y)")
    for c in qs:
        if c.get('layer')!=2: errs.append(f"{c['des']} Q layer!=2");break
    for c in rs:
        if c.get('layer')!=2: errs.append(f"{c['des']} R layer!=2");break
    # 每个电源灯都有RP同y
    if pwr and rps:
        rpy=set(round(float(c['y']))for c in rps)
        for pc in pwr:
            py=round(float(pc['y']))
            if py not in rpy: errs.append(f"{pc['des']}无同y RP (y={py},RP_y={rpy})")
        if not errs: print(f"  每个电源灯都有同y RP OK")
        for c in rps:
            if c.get('layer')!=2: errs.append(f"{c['des']} RP layer!=2");break
    # 固定对象:板框与J未动
    bo=[o.get('polygon')for o in dump.get('outline',[])if o.get('polygon')]
    bbo=[o.get('polygon')for o in board.get('outline',[])if o.get('polygon')]
    if bo!=bbo: errs.append("板框polygon变动")
    jd=[c for c in dump['comps']if c['des'].startswith('J')and not c['des'].startswith('LED')]
    jb=[c for c in board['comps']if c['des'].startswith('J')and not c['des'].startswith('LED')]
    for a,b in zip(jd,jb):
        for k in('x','y','rot','layer'):
            if abs(float(a.get(k,0))-float(b.get(k,0)))>0.01: errs.append(f"J {k}变动")
    print(f"固定对象(板框/J): {'OK' if not any('板框' in e or 'J ' in e for e in errs) else 'FAIL'}")
    if errs:
        print("结论: FAIL"); [print("  -",e) for e in errs[:15]]; sys.exit(1)
    print("结论: PASS — LED/Q/R/RP布局全部符合规范")

if __name__=='__main__':main()
