#!/usr/bin/env python3
# 只读审计: 从已落盘的 pcb list --include-pads JSON 提取 64p 连接器逐脚网表
import json, sys, collections

PWR = ('GND', '+5V', '+VLED')

def load_list(path):
    d = json.load(open(path, encoding='utf-8'))
    comps = d['result']['components'] if 'result' in d else d.get('components', [])
    return comps

def sockets(path, minpads=60):
    out = {}
    for c in load_list(path):
        pads = c.get('pads') or []
        if len(pads) < minpads:
            continue
        m = {}
        for pd in pads:
            try: pn = int(pd.get('padNumber'))
            except Exception: continue
            m[pn] = {'net': pd.get('net') or '', 'x': pd.get('x'), 'y': pd.get('y'), 'layer': pd.get('layer')}
        out[c['designator']] = {
            'layer': c.get('layer'), 'x': c.get('x'), 'y': c.get('y'), 'rot': c.get('rotation'),
            'mfr': c.get('manufacturerId'), 'npads': len(pads), 'pins': m}
    return out

def summarize(name, socks):
    print(f'== {name}: {len(socks)} sockets ==')
    net2sock = collections.defaultdict(set)
    for ds, s in socks.items():
        pins = s['pins']
        sig = {p: v['net'] for p, v in pins.items() if v['net'] and v['net'] not in PWR}
        pwr = collections.Counter(v['net'] for v in pins.values() if v['net'] in PWR)
        emp = [p for p, v in pins.items() if not v['net']]
        dup = [n for n, k in collections.Counter(sig.values()).items() if k > 1]
        for n in set(sig.values()):
            net2sock[n].add(ds)
        print(f"{ds}: pads={s['npads']} sig={len(sig)} pwr={dict(pwr)} empty={emp if emp else 0} dupSigOnSame={dup if dup else ''}")
        for n in sig.values():
            if n.startswith('FC2_') or 'CLK' in n:
                pass
    shared = {n: sorted(v) for n, v in net2sock.items() if len(v) > 1}
    print('-- signal nets shared across >1 socket --')
    for n, v in sorted(shared.items()):
        print(f'  {n} -> {v}')
    return net2sock

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'conn':
        socks = sockets('.work_route_20261205/bridge/CONN_pcb_list.json')
        # pins keys to str for json
        ser = {ds: {**{k: v for k, v in s.items() if k != 'pins'},
                    'pins': {str(p): v for p, v in s['pins'].items()}} for ds, s in socks.items()}
        json.dump(ser, open('.work_route_20261205/bridge/CONN_sockets.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        summarize('CONN', socks)
