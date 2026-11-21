#!/usr/bin/env python3
"""Parse B06-6_CONV2 board.json: list comps, footprints, pins/nets for planning."""
import json, sys, re

def main():
    board = json.load(open(sys.argv[1], encoding='utf-8'))
    comps = board['comps']
    print("=== OUTLINE ===")
    for o in board.get('outline', []):
        print(o)
    print("nPads=", board.get('nPads'), "n comps=", len(comps))
    from collections import Counter
    pref = Counter()
    for c in comps:
        d = c['des']
        m = re.match(r'^[A-Za-z]+', d)
        pref[m.group(0) if m else d[:2]] += 1
    print("prefix counts:", dict(pref))

    for group in ['U', 'LED', 'Q', 'R', 'RP', 'J']:
        print(f"\n=== {group} ===")
        gl = [c for c in comps if re.match(r'^' + group + r'(?![A-Za-z])', c['des'])]
        for c in gl:
            pins = c.get('pins', [])
            nets = [(p['n'], p['net']) for p in pins]
            print(f"{c['des']:16s} x={c['x']:>10.2f} y={c['y']:>10.2f} rot={c.get('rot')} "
                  f"L={c.get('layer')} fp={c.get('fp')} bbox={c.get('bbox')} pins={len(pins)}")
            print("    nets:", nets)

if __name__ == '__main__':
    main()
