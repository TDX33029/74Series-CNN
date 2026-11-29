import re, json, collections, sys

p = r".work\auth\netlist_B04R_b1.net"
lines = [l.rstrip() for l in open(p, encoding="utf-8", errors="replace")]
idx = max(i for i, l in enumerate(lines) if l.strip() == "]")
nets = collections.OrderedDict()
cur = None
for l in lines[idx + 1:]:
    s = l.strip()
    if not s:
        continue
    m = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s+(\S+)", s)
    if m:
        if cur:
            nets[cur].append((m.group(1), int(m.group(2))))
    else:
        cur = s
        nets.setdefault(cur, [])

b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]
bn = set(b["nets"])
en = set(nets)
print("build nets", len(bn), "netlist nets", len(en))
print("missing in netlist:", sorted(bn - en))
print("extra in netlist:", sorted(en - bn))
print("build front+back", len(b["front"]) + len(b["back"]), "nets", len(b["nets"]))
print("netlist components", len(set(d for ms in nets.values() for d, p in ms)))

jp = {}
for n, ms in nets.items():
    for d, p in ms:
        if d == "J1":
            jp[p] = n
print("J1 pins", len(jp), "missing", [p for p in range(1, 65) if p not in jp])
print("J1 11-40", len([p for p in jp if 11 <= p <= 40]))
print("J1 41-64", len([p for p in jp if 41 <= p <= 64]))
