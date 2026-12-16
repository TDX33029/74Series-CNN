#!/usr/bin/env python3
# 离线只读: CONN底板插座物理槽位序 vs 板卡原理图脚网的逐脚/集合比对(多映射尝试)
import json, collections

PWR = ('GND', '+5V', '+VLED')

def conn_nets():
    d = json.load(open('.work_route_20261205/bridge/CONN_sockets.json', encoding='utf-8'))
    out = {}
    for ds, s in d.items():
        m = {}
        for k, v in s['pins'].items():
            m[int(k)] = v.get('net') or ''
        out[ds] = {'rot': s.get('rot'), 'layer': s.get('layer'), 'pins': m}
    return out

def sch_big(path):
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
        # 原理图引脚坐标(若有)留作物理序用: pinNumber -> (net,x,y)
        xy = {}
        for p in pins:
            try: pn = int(p.get('pinNumber'))
            except Exception: continue
            xy[pn] = (p.get('net') or '', p.get('x'), p.get('y'))
        out[ds] = {'pins': m, 'xy': xy, 'mirror': c.get('mirror'), 'rotation': c.get('rotation')}
    return out

def report(cds, cpins, bds, bpins):
    print(f'=== CONN.{cds} vs {bds} ===')
    # 映射尝试: identity, 65-n, 奇偶对调(同行两脚互换: n奇->n+1, n偶->n-1)
    def swap_pair(n):
        return n + 1 if n % 2 == 1 else n - 1
    maps = {
        'identity': (lambda n: n),
        'rev65': (lambda n: 65 - n),
        'pairswap': swap_pair,
        'rev+pairswap': (lambda n: swap_pair(65 - n)),
    }
    for name, f in maps.items():
        bad = []
        for pn in range(1, 65):
            a = cpins.get(pn, '<缺>')
            b = bpins.get(f(pn), '<缺>')
            if a != b:
                bad.append(pn)
        print(f'  {name}: 不一致 {len(bad)}/64')
    cset = {v for v in cpins.values() if v and v not in PWR}
    bset = {v for v in bpins.values() if v and v not in PWR}
    print(f'  CONN独有信号网({len(cset-bset)}): {sorted(cset-bset)}')
    print(f'  板卡独有信号网({len(bset-cset)}): {sorted(bset-cset)}')
    cp = collections.Counter(v for v in cpins.values() if v in PWR)
    bp = collections.Counter(v for v in bpins.values() if v in PWR)
    print(f'  电源: CONN={dict(cp)} 板卡={dict(bp)}')
    print(f'  空脚: CONN={[p for p,v in sorted(cpins.items()) if not v]} 板卡={[p for p,v in sorted(bpins.items()) if not v]}')
    # 细看 identity 差异(只打印前40)
    print('  identity 差异明细(前40):')
    n = 0
    for pn in range(1, 65):
        a = cpins.get(pn, '<缺>'); b = bpins.get(pn, '<缺>')
        if a != b:
            print(f'    pin{pn}: CONN={a!r} 板卡={b!r}')
            n += 1
            if n >= 40: break
    print()

if __name__ == '__main__':
    C = conn_nets()
    pairs = [
        ('B01_SUPERVISOR', '.work_route_20261205/bridge/conn_check/BRD_B01_Conn.json'),
        ('B02_TIMING', '.work_route_20261205/bridge/conn_check/BRD_B02_Conn.json'),
        ('B11-1_BUSFAB', '.work_route_20261205/bridge/conn_check/BRD_B11-1_Conn.json'),
    ]
    for cds, path in pairs:
        for bds, info in sch_big(path).items():
            print(f'板卡器件 {bds} mirror={info["mirror"]} rot={info["rotation"]}')
            report(cds, C[cds]['pins'], bds, info['pins'])
