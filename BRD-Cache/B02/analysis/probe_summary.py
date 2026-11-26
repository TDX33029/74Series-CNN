import json, sys, collections

path = sys.argv[1]
with open(path, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

print("TOP KEYS:", list(data.keys()))
pins = data["pins"]
fields = pins["fields"]
print("PIN FIELDS:", fields)
rows = pins["rows"]
print("PIN ROW COUNT:", len(rows))

fi = {name: i for i, name in enumerate(fields)}
net_col = fi["NET_NAME"]
nettype_col = fi["NET_TYPE"]

nets = collections.Counter()
net_pins = collections.defaultdict(list)
for r in rows:
    net = r[net_col]
    nets[net] += 1
    net_pins[net].append(r)

print("\n=== NET NAME COUNTS (top 40) ===")
for net, cnt in nets.most_common(40):
    print(f"  {net!r:30s} {cnt}")

print("\n=== POWER NET DETAIL ===")
for target in ["GND", "+5V", "+VLED"]:
    rs = net_pins.get(target, [])
    print(f"\n--- {target}: {len(rs)} pin rows ---")
    layers = collections.Counter(r[fi["LAYER"]] for r in rs)
    print("  layers:", dict(layers))
    types = collections.Counter(r[fi["PIN_TYPE"]] for r in rs)
    print("  pin_types:", dict(types))
    shapes = collections.Counter(r[fi["PAD_SHAPE"]] for r in rs)
    print("  pad_shapes:", dict(shapes))
    # unique pin names
    comps = collections.Counter()
    for r in rs:
        pinname = r[fi["PIN_NAME"]]
        comp = pinname.split("_")[0] if "_" in pinname else pinname
        comps[comp] += 1
    print("  component count:", len(comps))
