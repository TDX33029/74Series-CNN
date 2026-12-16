#!/usr/bin/env python3
"""离线扫描全部 .enet, 提取每板 64 脚器件的逐脚网, 与 CONN 底板逐脚比对(多映射)"""
import json, os, re, collections, glob

PWR = ('GND', '+5V', '+VLED')
BASE = '.work_route_20261205/bridge/netlists_fresh_20261211'

def parse_enet(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    # 网络块: 以单独一行的 '(' 开头, 网络名在下一行, 最后一行 ')'
    nets = {}
    for m in re.finditer(r'(?m)^\(\s*\n([^\n]+)\n(.*?)^\)\s*$', text, re.S):
        net = m.group(1).strip()
        pins = []
        for line in m.group(2).splitlines():
            line = line.strip()
            mm = re.match(r'^([A-Za-z0-9_]+)-(\d+)\s', line)
            if mm:
                pins.append((mm.group(1), int(mm.group(2))))
        nets[net] = pins
    pin2net = collections.defaultdict(dict)
    for net, pins in nets.items():
        for d, p in pins:
            pin2net[d][p] = net
    return pin2net, nets

def conn_nets():
    d = json.load(open('.work_route_20261205/bridge/CONN_sockets.json', encoding='utf-8'))
    out = {}
    for ds, s in d.items():
        out[ds] = {int(k): (v.get('net') or '') for k, v in s['pins'].items()}
    return out

def best_map(cpins, bpins):
    def swap(n):
        return n + 1 if n % 2 == 1 else n - 1
    maps = {
        'identity': lambda n: n,
        'rev65': lambda n: 65 - n,
        'pairswap': swap,
        'rev+pair': lambda n: swap(65 - n),
    }
    res = {}
    for name, f in maps.items():
        bad = sum(1 for pn in range(1, 65) if cpins.get(pn, '<缺>') != bpins.get(f(pn), '<缺>'))
        res[name] = bad
    best = min(res, key=res.get)
    return best, res[best], res

def setdiff(cpins, bpins):
    cs = {v for v in cpins.values() if v and v not in PWR}
    bs = {v for v in bpins.values() if v and v not in PWR}
    return sorted(cs - bs), sorted(bs - cs)

def main():
    C = conn_nets()
    boards = {
        'B01_SUPERVISOR': 'B01_SUPERVISOR', 'B02_TIMING': 'B02_TIMING',
        'B11-1_BUSFAB': 'B11-1_BUSFAB', 'B11-2_BUSFAB': 'B11-2_BUSFAB',
        'B12-1_HOSTIO': 'B12-1_HOSTIO', 'B12-2_HOSTIO': 'B12-2_HOSTIO', 'B12-3_HOSTIO': 'B12-3_HOSTIO',
    }
    for i in range(1, 9): boards[f'B03-{i}_MEMORY'] = f'B03-{i}_MEMORY'
    for i in range(1, 12): boards[f'B04R_CONV1-{i}'] = f'B04R_CONV1-{i}'
    grp = [('B05_POOL1_EXT', 'B05A_POOL1_b'), ('B06_CONV2_EXT', 'B06A_CONV2_b'),
           ('B07_POOL2_EXT', 'B07A_POOL2_b'), ('B08_FC1_EXT', 'B08A_FC1_b'),
           ('B09_FC2_EXT', 'B09A_FC2_b'), ('B10_ARGMAX_EXT', 'B10A_ARGMAX_b')]
    out = {}
    for cds, fname in boards.items():
        path = os.path.join(BASE, fname + '.enet')
        if not os.path.exists(path):
            print(f'{cds}: 缺网表文件 {fname}'); continue
        p2n, _ = parse_enet(path)
        big = {d: m for d, m in p2n.items() if len(m) >= 60}
        if not big:
            print(f'{cds}: 无大脚器件(最大脚数={max((len(m) for m in p2n.values()), default=0)})'); continue
        for bds, bm in big.items():
            best, nbad, allscores = best_map(C[cds], bm)
            co, bo = setdiff(C[cds], bm)
            print(f'{cds} vs {bds}({fname}): 最优={best} 不一致={nbad}/64 scores={allscores}')
            if co or bo:
                print(f'   CONN独有={co}')
                print(f'   板卡独有={bo}')
            out.setdefault(cds, []).append({'dev': bds, 'best': best, 'nbad': nbad, 'conn_only': co, 'brd_only': bo})
    # B05-B10 组: 逐子板找 >=60 脚器件
    for cds, prefix in grp:
        files = sorted(glob.glob(os.path.join(BASE, prefix + '*.enet')))
        found = []
        for path in files:
            p2n, _ = parse_enet(path)
            big = {d: m for d, m in p2n.items() if len(m) >= 60}
            for bds, bm in big.items():
                best, nbad, allscores = best_map(C[cds], bm)
                co, bo = setdiff(C[cds], bm)
                found.append((os.path.basename(path), bds, best, nbad, co, bo))
        print(f'=== {cds}: 在{len(files)}个子板网表中找到 {len(found)} 个大脚器件 ===')
        for fn, bds, best, nbad, co, bo in found:
            print(f'  {fn} {bds}: 最优={best} 不一致={nbad}/64')
            if co: print(f'    CONN独有={co}')
            if bo: print(f'    板卡独有={bo}')
        out[cds] = [{'file': fn, 'dev': bds, 'best': best, 'nbad': nbad, 'conn_only': co, 'brd_only': bo}
                    for fn, bds, best, nbad, co, bo in found]
    json.dump(out, open('.work_route_20261205/bridge/conn_check/enet_scan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
