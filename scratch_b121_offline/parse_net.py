#!/usr/bin/env python3
"""Parse Protel netlist -> net name -> list of (des, pin)."""
import sys, json, re

def parse(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    nets = {}
    i = 0
    n = len(lines)
    while i < n:
        s = lines[i].strip()
        if s == '(':
            # net block: name on next line(s) until first pin line
            j = i + 1
            name = lines[j].strip()
            j += 1
            members = []
            while j < n and lines[j].strip() != ')':
                ln = lines[j].strip()
                if ln:
                    # first token: DES-PIN
                    m = re.match(r'^(\S+?)-(\d+)\s', ln)
                    if m:
                        members.append((m.group(1), m.group(2)))
                    else:
                        # sometimes name line wrapped; ignore
                        pass
                j += 1
            nets[name] = members
            i = j + 1
        else:
            i += 1
    return nets

if __name__ == '__main__':
    nets = parse(sys.argv[1])
    json.dump(nets, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('nets', len(nets), 'total pins', sum(len(v) for v in nets.values()))
