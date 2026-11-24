import json, sys, itertools

path = sys.argv[1]
with open(path, 'r', encoding='utf-8') as f:
    plan = json.load(f)

EPS = 1e-6
print("=== NET NAMES (%d) ===" % len(plan))
for i, net in enumerate(plan):
    print(i, net.get("net"), "lines=%d" % len(net.get("lines", [])), "vias=%d" % len(net.get("vias", [])))

# Represent each segment by (orientation, line-key, interval lo, hi) on a projection axis.
def classify(l):
    x1, y1, x2, y2 = float(l["X1"]), float(l["Y1"]), float(l["X2"]), float(l["Y2"])
    dx, dy = x2 - x1, y2 - y1
    if abs(dy) < EPS:       # horizontal: key=y, project x
        return ('H', round(y1, 4), sorted((x1, x2)))
    if abs(dx) < EPS:       # vertical: key=x, project y
        return ('V', round(x1, 4), sorted((y1, y2)))
    # diagonal 45 deg only
    if abs(abs(dx) - abs(dy)) < EPS:
        m = 1 if dx * dy > 0 else -1
        if m == 1:
            key = round(y1 - x1, 4)   # y - x = c
        else:
            key = round(y1 + x1, 4)   # y + x = c
        return ('D%d' % m, key, sorted((x1, x2)))
    return ('ANY', round(math.atan2(dy, dx), 6) if False else None, None)

overlaps = []
for net in plan:
    name = net.get("net", "?")
    by_layer = {}
    for li, l in enumerate(net.get("lines", [])):
        c = classify(l)
        by_layer.setdefault(l["Layer"], []).append((li, l, c))
    for layer, segs in by_layer.items():
        for (li1, l1, c1), (li2, l2, c2) in itertools.combinations(segs, 2):
            if c1[0] == 'ANY' or c2[0] == 'ANY':
                continue
            if c1[0] != c2[0] or abs(c1[1] - c2[1]) > EPS:
                continue
            lo = max(c1[2][0], c2[2][0])
            hi = min(c1[2][1], c2[2][1])
            if hi - lo > EPS:
                overlaps.append((name, layer, li1, li2, c1, c2, hi - lo, l1, l2))

print("\n=== COLLINEAR OVERLAPPING PAIRS (%d) ===" % len(overlaps))
for o in overlaps:
    print("net=%s layer=%s idx=%d,%d type=%s key=%s  seg1=(%s,%s)-(%s,%s)  seg2=(%s,%s)-(%s,%s)  ovl=%.4f" %
          (o[0], o[1], o[2], o[3], o[4][0], o[4][1],
           o[7]["X1"], o[7]["Y1"], o[7]["X2"], o[7]["Y2"],
           o[8]["X1"], o[8]["Y1"], o[8]["X2"], o[8]["Y2"], o[6]))
print("RESULT:", "FAIL_OVERLAP" if overlaps else "PASS")
