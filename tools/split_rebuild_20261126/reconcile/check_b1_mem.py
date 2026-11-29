import json, collections
m = json.load(open(r".work\auth\B04_model.json", encoding="utf-8"))
idx = {d["uid"]: i for i, d in enumerate(m["devices"])}
b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]
mem = collections.defaultdict(list)
for grp in ("front", "back"):
    for d in b[grp]:
        i = idx[d["uid"]]
        for pin, net in m["dev_pins"][i].items():
            # net is like B04-1_CONV1::$3N9453
            if "::$" in net:
                net = "AUTO_" + net.split("::$", 1)[1]
            mem[net].append((d["ref"], pin))
print("nets in mem", len(mem), "declared", len(b["nets"]))
print("declared missing members", sorted(set(b["nets"]) - set(mem)))
extra = set(mem) - set(b["nets"])
print("extra nets", len(extra), sorted(extra)[:10])
print("--- AUTO counts ---")
for n in sorted(b["nets"]):
    if n.startswith("AUTO_"):
        print(n, len(mem.get(n, [])))
