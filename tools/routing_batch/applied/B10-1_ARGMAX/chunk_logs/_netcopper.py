import json, sys, collections

# usage: _netcopper.py <dump.json> <chunk_plan.json>
dump = json.load(open(sys.argv[1], encoding='utf-8'))
plan = json.load(open(sys.argv[2], encoding='utf-8'))
want = [n.get('net') for n in plan]
cu = dump.get('copper') or {}
lines = cu.get('lines') or []
vias = cu.get('vias') or []
lc = collections.Counter(l.get('net') for l in lines)
vc = collections.Counter(v.get('net') for v in vias)
for net in want:
    print('%-48s lines=%-4d vias=%-3d' % (net, lc.get(net, 0), vc.get(net, 0)))
