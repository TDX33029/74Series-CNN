# -*- coding: utf-8 -*-
"""Filter a route_in.txt to a subset of nets (ids renumbered 1..k).
usage: python filter_in.py <in.txt> <out.txt> name1 name2 ...
"""
import sys

src, dst = sys.argv[1], sys.argv[2]
want = set(sys.argv[3:])
lines = open(src, encoding='utf-8').read().split('\n')
npads, nnets = map(int, lines[0].split())
padlines = [l.split() for l in lines[1:1 + npads]]
rest = [l for l in lines[1 + npads:] if l.strip()]
blocks = []
for i in range(0, len(rest), 2):
    hdr = rest[i].split()
    blocks.append((int(hdr[0]), hdr[1], int(hdr[2]), rest[i + 1]))
sel = [b for b in blocks if b[1] in want]
remap = {b[0]: k + 1 for k, b in enumerate(sel)}
for pl in padlines:
    nid = int(pl[2])
    pl[2] = str(remap.get(nid, 0))
with open(dst, 'w', encoding='utf-8') as f:
    f.write('%d %d\n' % (npads, len(sel)))
    for pl in padlines:
        f.write(' '.join(pl) + '\n')
    for nid, name, cnt, pads in sel:
        f.write('%d %s %d\n%s\n' % (remap[nid], name, cnt, pads))
print('selected', len(sel), 'of', len(blocks))
