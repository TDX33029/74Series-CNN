import json, collections, re

m = json.load(open(r".work\auth\B04_model.json", encoding="utf-8"))
idx = {(d["board"], d["uid"]): i for i, d in enumerate(m["devices"])}
b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]

expected = {}
for grp in ("front", "back"):
    for d in b[grp]:
        i = idx[(d["board"], d["uid"])]
        for pin, net in m["dev_pins"][i].items():
            if "::$" in net:
                net = "AUTO_" + net.split("::$", 1)[1]
            expected[(d["ref"], int(pin))] = net

p = r".work\auth\netlist_B04R_b1.net"
lines = [l.rstrip() for l in open(p, encoding="utf-8", errors="replace")]
start = max(i for i, l in enumerate(lines) if l.strip() == "]")
got = {}
cur = None
for l in lines[start + 1:]:
    s = l.strip()
    if not s:
        continue
    mm = re.match(r"^([A-Za-z0-9_]+)-(\d+)\s+(\S+)", s)
    if mm:
        got[(mm.group(1), int(mm.group(2)))] = cur
    else:
        cur = s

missing = [(k, v) for k, v in expected.items() if k not in got]
print("expected pins", len(expected), "netlist pins", len(got), "missing", len(missing))
print("missing by ref", dict(collections.Counter(k[0] for k, v in missing)))
print("first 30 missing:", missing[:30])
extra = [k for k in got if k not in expected]
print("extra pins", len(extra), extra[:10])
mis = [(k, expected[k], got[k]) for k in expected if k in got and expected[k] != got[k]]
print("net mismatch", len(mis), mis[:10])
