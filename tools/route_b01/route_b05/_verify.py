"""Zero-change + routing verification for B05-2_POOL1 before/final dumps."""
import json, sys, hashlib

BASE = 'tools/route_b01/route_b05/'


def canon(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def sha(o):
    return hashlib.sha256(canon(o).encode('utf-8')).hexdigest()


def comp_map(d):
    out = {}
    for c in d['components']:
        key = c.get('designator', '') + '|' + str(c.get('primitiveId'))
        out[key] = {k: c.get(k) for k in ('primitiveId', 'uniqueId', 'designator', 'name',
                                          'device', 'layer', 'x', 'y', 'rotation', 'bbox', 'pads')}
    return out


def main():
    b = json.load(open(BASE + 'B05-2_POOL1_before.json', encoding='utf-8'))
    f = json.load(open(BASE + 'B05-2_POOL1_final.json', encoding='utf-8'))
    cb, cf = comp_map(b), comp_map(f)
    print('=== ZERO-CHANGE ===')
    print('components before/after:', len(cb), len(cf))
    only_b = sorted(set(cb) - set(cf))
    only_f = sorted(set(cf) - set(cb))
    changed = [k for k in set(cb) & set(cf) if canon(cb[k]) != canon(cf[k])]
    print('only-before', len(only_b), only_b[:5])
    print('only-after', len(only_f), only_f[:5])
    print('changed components', len(changed), changed[:10])
    print('component-set sha before/after:', sha(cb)[:16], sha(cf)[:16])
    print('outline before/after:', b['outline'], f['outline'])
    print('outline identical:', canon(b['outline']) == canon(f['outline']))
    sb = sorted(canon(x) for x in b['silk'])
    sf = sorted(canon(x) for x in f['silk'])
    print('silk count before/after:', len(sb), len(sf))
    print('silk identical:', sb == sf)
    if sb != sf:
        db = [x for x in sb if x not in set(sf)]
        df = [x for x in sf if x not in set(sb)]
        print('  silk only-before:', len(db), [x[:120] for x in db[:3]])
        print('  silk only-after:', len(df), [x[:120] for x in df[:3]])
    print('=== ROUTING ===')
    print('layers before/after:', b['copperLayers'], f['copperLayers'])
    for key in ('lines', 'arcs', 'vias', 'pours', 'poured', 'regions', 'fills'):
        print('%s before/after:' % key, len(b['copper'][key]), len(f['copper'][key]))
    nets = set()
    for ln in f['copper']['lines']:
        n = ln.get('net')
        if n:
            nets.add(n)
    print('nets with track copper (final):', len(nets))
    print('=== DRC ===')
    for p in ('B05-2_POOL1_final_drc.json', 'B05-2_POOL1_final_drc_window2.json'):
        try:
            t = open(BASE + p, encoding='utf-8').read()
            d = json.loads(t[t.find('{'): t.rfind('}') + 1])
            print(p, 'passed=', d.get('passed'), 'total=', d.get('total'), 'counts=', d.get('counts'))
        except Exception as e:
            print(p, 'parse error', e)


if __name__ == '__main__':
    main()
