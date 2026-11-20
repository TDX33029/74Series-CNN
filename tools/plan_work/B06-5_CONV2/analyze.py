# -*- coding: utf-8 -*-
"""B06-5_CONV2 offline placement analysis: netlist weights + pad geometry."""
import re, collections, itertools, json, math

BASE = 'D:/Document/tempPrj/74Series-CNN/'
BOARD = BASE + 'tools/plan_work/data/B06-5_board.json'

EXCLUDE_NETS = {'GND', 'VCC', '+5V', '+VLED'}


def parse_netlist_weights(path):
    txt = open(path, encoding='utf-8', errors='replace').read()
    netpins = collections.defaultdict(set)
    # nets appear as "( NAME\n U8001-15 \n ... )" blocks after the component list
    for m in re.finditer(r'\(\s*\n\s*([^\s(]+)\s*\n([^)]*?)\)', txt):
        name = m.group(1).strip()
        for p in re.findall(r'\b([A-Za-z]\w*)-(\d+)\b', m.group(2)):
            netpins[name].add(p[0] + '-' + p[1])
    pairs = collections.Counter()
    net_chips = {}
    for name, pins in netpins.items():
        if name in EXCLUDE_NETS or name.startswith('$'):
            continue
        chips = sorted(set(p.split('-')[0] for p in pins if p.split('-')[0].startswith('U')))
        if len(chips) < 2:
            continue
        net_chips[name] = chips
        for a, b in itertools.combinations(chips, 2):
            pairs[(a, b)] += 1
    return pairs, net_chips


def main():
    pairs, net_chips = parse_netlist_weights(BASE + 'netlist_compare_v2/jlc_netlists/B06-5_CONV2__S08_Conv2.net')
    pairs2, net_chips2 = parse_netlist_weights(BASE + 'netlist_compare_v2/jlc_netlists/B06-5_CONV2__B06_Conn.net')
    print('S08_Conv2 nets:', len(net_chips), ' B06_Conn nets:', len(net_chips2))
    print('top pairs (S08):')
    for (a, b), w in pairs.most_common(60):
        print('  %-7s %-7s %d' % (a, b, w))
    print('top pairs (Conn not in S08):')
    for (a, b), w in pairs2.most_common():
        if pairs.get((a, b), 0) == 0:
            print('  %-7s %-7s %d' % (a, b, w))
    json.dump({'s08': {'%s|%s' % k: v for k, v in pairs.items()},
               'conn': {'%s|%s' % k: v for k, v in pairs2.items()}},
              open(BASE + 'tools/plan_work/B06-5_CONV2/pairs.json', 'w'), indent=1)

    # ---- pad geometry per comp ----
    bd = json.load(open(BOARD, encoding='utf-8'))
    out = {}
    for c in bd['comps']:
        ox, oy = c['x'], c['y']
        halfx = halfy = 0.0
        maxpad = 0.0
        for p in c['pins']:
            shp = p['pad']
            w, h = shp[1], shp[2]
            maxpad = max(maxpad, w, h)
            d = abs(((p.get('rot', 0) % 180) + 180) % 180)
            hw, hh = (w / 2, h / 2) if (d < 45 or d > 135) else (h / 2, w / 2)
            halfx = max(halfx, abs(p['x'] - ox) + hw)
            halfy = max(halfy, abs(p['y'] - oy) + hh)
        out[c['des']] = dict(fp=c['fp'], halfx=round(halfx, 2), halfy=round(halfy, 2),
                             maxpad=round(maxpad, 2), rot=c['rot'], layer=c['layer'])
    json.dump(out, open(BASE + 'tools/plan_work/B06-5_CONV2/padgeom.json', 'w'), indent=1)
    print('\npad geometry (des: halfx halfy maxpad) for U chips:')
    for des in sorted(out):
        if des.startswith('U') and not des.startswith('U8116') and not des.startswith('U8151'):
            g = out[des]
            print('  %-7s hx=%-7g hy=%-7g maxpad=%-5g %s' % (des, g['halfx'], g['halfy'], g['maxpad'], g['fp'][:28]))


if __name__ == '__main__':
    main()
