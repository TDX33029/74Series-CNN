# -*- coding: utf-8 -*-
"""Parse protel netlist: extract U part types and per-chip pin nets."""
import re, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

NL = r"D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-1_CONV2__S08_Conv2.net"
txt = open(NL, encoding='utf-8', errors='replace').read()

# Blocks: [ ... ] each starting with DESIGNATOR\n<des>\nFOOTPRINT\n...
blocks = re.findall(r'\[\s*\n(.*?)\n\s*\]', txt, re.S)
comps = {}
for b in blocks:
    lines = [l.strip() for l in b.split('\n') if l.strip()]
    if len(lines) < 4: continue
    if lines[0] != 'DESIGNATOR': continue
    des = lines[1]
    fp = lines[3]
    part = lines[5] if len(lines) > 5 else '?'
    comps[des] = {'fp': fp, 'part': part}

# Pins: blocks of form "(\nNETNAME \nU8066-1 ...\n)" — findall ALL of them
pins = {}
for m in re.finditer(r'\(\s*\n(.*?)\n\s*\)', txt, re.S):
    netsec = m.group(1)
    lines = netsec.split('\n')
    net = lines[0].strip()
    for line in lines[1:]:
        toks = line.split()
        for t in toks:
            mm = re.match(r'([A-Za-z_][0-9A-Za-z_]*)-([0-9]+)$', t)
            if mm:
                des, pin = mm.group(1), mm.group(2)
                pins.setdefault(des, {})[pin] = net

print("=== U part types ===")
for des in sorted(comps):
    if des.startswith('U'):
        print(des, comps[des]['part'], comps[des]['fp'])

print("\n=== per-U pin nets ===")
out = {}
for des in sorted(comps):
    if not des.startswith('U'): continue
    pn = pins.get(des, {})
    out[des] = {'part': comps[des]['part'], 'pins': pn}
    print(des, comps[des]['part'])
    print('  ', json.dumps(pn, ensure_ascii=False))

print("\n=== net membership for LED-related nets ===")
# invert
net2 = {}
for des, pn in pins.items():
    for p, n in pn.items():
        net2.setdefault(n, []).append(des + '-' + p)
# print nets that touch LEDs or the $5N LED module nets
import collections
lednets = set()
for n, members in net2.items():
    if any(m.startswith('LED') for m in members):
        lednets.add(n)
for n in sorted(lednets):
    print(n, sorted(net2[n]))

json.dump({'comps': comps, 'pins': pins}, open(r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\B06-1_CONV2\nl_parse.json", 'w'), ensure_ascii=False, indent=1)
