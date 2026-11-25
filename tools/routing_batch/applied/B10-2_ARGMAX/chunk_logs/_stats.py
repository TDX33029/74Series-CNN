import json, sys, collections, hashlib

EXCLUDE = {'GND', '+5V', '+VLED'}

def is_clearance(rule):
    if not isinstance(rule, str):
        return False
    low = rule.lower()
    return ('clearance' in low) or ('间距' in rule)

def stats(drc_path):
    with open(drc_path, encoding='utf-8', errors='replace') as f:
        s = f.read()
    obj = json.loads(s)
    d = obj if 'violations' in obj else obj.get('result', obj)
    v = d.get('violations') or []
    ce = [r for r in v if isinstance(r, dict) and r.get('rule') == 'Connection Error']
    net_counts = collections.Counter(str(r.get('net')) for r in ce)
    sig = {n: c for n, c in net_counts.items() if n not in EXCLUDE}
    power = {n: c for n, c in net_counts.items() if n in EXCLUDE}
    clr = [r for r in v if isinstance(r, dict) and is_clearance(r.get('rule'))]
    return {
        'total': d.get('total'), 'passed': d.get('passed'),
        'counts': d.get('counts'),
        'signal_unconnected': sum(sig.values()), 'signal_nets': len(sig),
        'signal_net_counts': dict(sig),
        'power_unconnected': sum(power.values()), 'power_breakdown': dict(power),
        'clearance': len(clr),
        'clearance_messages': [r.get('message') or r.get('msg') or str(r) for r in clr],
        'clearance_raw': clr,
    }

def dump_hash(dump_path):
    d = json.load(open(dump_path, encoding='utf-8'))
    out = {'copperLayers': d.get('copperLayers'), 'components': len(d.get('components') or []),
           'copper_lines': len(d.get('copper') or {}), 'partial': d.get('partial')}
    for k in ('components', 'outline', 'silk', 'rules', 'copperLayers'):
        blob = json.dumps(d.get(k), sort_keys=True, ensure_ascii=False).encode('utf-8')
        out[k + '_sha'] = hashlib.sha256(blob).hexdigest()[:16]
    return out

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'drc':
        print(json.dumps(stats(sys.argv[2]), ensure_ascii=False, indent=2))
    elif mode == 'dump':
        print(json.dumps(dump_hash(sys.argv[2]), ensure_ascii=False, indent=2))
