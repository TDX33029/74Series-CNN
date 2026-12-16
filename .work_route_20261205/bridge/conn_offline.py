#!/usr/bin/env python3
# 离线只读比对: CONN底板插座(pin->net) vs 板卡64p排针原理图(pin->net)
# 模式: identity(同脚号) / reversed(脚号镜像 65-n) / set(网络集合差)
import json, sys, collections

PWR = ('GND', '+5V', '+VLED')

def conn_sockets():
    d = json.load(open('.work_route_20261205/bridge/CONN_sockets.json', encoding='utf-8'))
    return d

def sch_big_pins(path):
    d = json.load(open(path, encoding='utf-8'))
    comps = (d.get('result') or {}).get('components') or []
    out = {}
    for c in comps:
        ds = c.get('designator')
        pins = c.get('pins') or []
        if not ds or len(pins) < 60:
            continue
        m = {}
        for p in pins:
            try: pn = int(p.get('pinNumber'))
            except Exception: continue
            m[pn] = p.get('net') or ''
        out[ds] = m
    return out

def cmp_one(conn_ds, conn_pins, brd_ds, brd_pins):
    print(f'--- CONN.{conn_ds} (rot={conn_sockets_cache[conn_ds].get("rot")}) vs {brd_ds} ---')
    iddiff = []; revdiff = []
    for pn in range(1, 65):
        a = conn_pins.get(str(pn), conn_pins.get(pn, '<缺>'))
        b = brd_pins.get(pn, '<缺>')
        b2 = brd_pins.get(65 - pn, '<缺>')
        if a != b: iddiff.append((pn, a, b))
        if a != b2: revdiff.append((pn, a, b2))
    print(f'  identity 同脚号不一致 {len(iddiff)}/64 ; reversed(65-n) 不一致 {len(revdiff)}/64')
    best = iddiff if len(iddiff) <= len(revdiff) else revdiff
    mode = 'identity' if len(iddiff) <= len(revdiff) else 'reversed'
    print(f'  最优朝向≈{mode}, 差异 {len(best)} 脚:')
    for pn, a, b in best:
        print(f'    pin{pn}: CONN={a!r} 板卡={b!r}')
    cset = {v for v in conn_pins.values() if v and v not in PWR}
    bset = {v for v in brd_pins.values() if v and v not in PWR}
    print(f'  信号网集合: CONN独有={sorted(cset-bset)}')
    print(f'  信号网集合: 板卡独有={sorted(bset-cset)}')
    cp = collections.Counter(v for v in conn_pins.values() if v in PWR)
    bp = collections.Counter(v for v in brd_pins.values() if v in PWR)
    print(f'  电源脚: CONN={dict(cp)} 板卡={dict(bp)}')
    cemp = [p for p, v in conn_pins.items() if not v]
    bemp = [p for p, v in brd_pins.items() if not v]
    print(f'  空脚: CONN={cemp} 板卡={bemp}')
    return best

if __name__ == '__main__':
    cs = conn_sockets()
    conn_sockets_cache = cs
    pairs = [
        ('B01_SUPERVISOR', '.work_route_20261205/bridge/conn_check/BRD_B01_Conn.json'),
        ('B02_TIMING', '.work_route_20261205/bridge/conn_check/BRD_B02_Conn.json'),
        ('B11-1_BUSFAB', '.work_route_20261205/bridge/conn_check/BRD_B11-1_Conn.json'),
    ]
    for cds, path in pairs:
        brd = sch_big_pins(path)
        print(f'### {path}: {list(brd.keys())}')
        for bds, bp in brd.items():
            cmp_one(cds, cs[cds]['pins'], bds, bp)
