import json, collections

b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]
wires = json.load(open(r".work\auth\b1_wires.json", encoding="utf-8"))
# Build endpoint map
ep = collections.defaultdict(list)
for w in wires:
    ln = w.get("line") or []
    if len(ln) < 4:
        continue
    x1, y1, x2, y2 = [int(v) for v in ln[:4]]
    ep[(x1, y1)].append(w["net"])
    ep[(x2, y2)].append(w["net"])
# Also load pin coords from EDA output? We have not saved them. Use build x/y? Pin coords unknown.
# Instead, just report wire net counts and duplicates endpoints.
print("wires", len(wires), "unique nets", len(set(w["net"] for w in wires)))
print("endpoint collisions", sum(1 for k, v in ep.items() if len(v) > 1), "of", len(ep))
for k, v in list(ep.items()):
    if len(v) > 1:
        print("COLL", k, v)
        if sum(1 for _ in range(1)) > 20:
            break
# net -> wire count
cnt = collections.Counter(w["net"] for w in wires)
print("nets with >1 wires", [(n, c) for n, c in cnt.items() if c > 1][:40])
