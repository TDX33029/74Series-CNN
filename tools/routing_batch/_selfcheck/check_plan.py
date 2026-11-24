import json, sys, itertools

path = sys.argv[1]
with open(path, 'r', encoding='utf-8') as f:
    plan = json.load(f)

print("nets:", len(plan))
total_lines = 0
total_vias = 0
overlaps = []
degenerate = []

EPS = 1e-6

def seg_info(l):
    x1, y1, x2, y2 = l["X1"], l["Y1"], l["X2"], l["Y2"]
    if abs(y1 - y2) < EPS:  # horizontal
        a, b = sorted((x1, x2))
        return ('H', round(y1, 4), a, b)
    if abs(x1 - x2) < EPS:  # vertical
        a, b = sorted((y1, y2))
        return ('V', round(x1, 4), a, b)
    return ('D', None, None, None)  # diagonal

for ni, net in enumerate(plan):
    name = net.get("net", "?")
    lines = net.get("lines", [])
    vias = net.get("vias", [])
    total_lines += len(lines)
    total_vias += len(vias)
    # group by layer
    by_layer = {}
    for li, l in enumerate(lines):
        by_layer.setdefault(l["Layer"], []).append((li, l))
        info = seg_info(l)
        if info[0] == 'D' or abs(info[3] - info[2]) < EPS:
            degenerate.append((name, l["Layer"], li, l))
    for layer, segs in by_layer.items():
        parsed = [(li, l, seg_info(l)) for li, l in segs]
        for (li1, l1, s1), (li2, l2, s2) in itertools.combinations(parsed, 2):
            if s1[0] == 'D' or s2[0] == 'D':
                continue
            if s1[0] != s2[0]:
                continue
            if abs(s1[1] - s2[1]) > EPS:
                continue  # different infinite line
            # overlap length of intervals [a1,b1] and [a2,b2]
            lo = max(s1[2], s2[2])
            hi = min(s1[3], s2[3])
            if hi - lo > EPS:
                overlaps.append((name, layer, li1, li2, s1, s2, hi - lo))

print("total_lines:", total_lines)
print("total_vias:", total_vias)
print("degenerate/diagonal segs:", len(degenerate))
for d in degenerate[:20]:
    print("  DEG", d[0], "layer", d[1], "idx", d[2], d[3])
print("collinear overlapping pairs:", len(overlaps))
for o in overlaps[:100]:
    print("  OVL net=%s layer=%s idx=%d,%d axis=%s c=%s interval1=%s..%s interval2=%s..%s ovl=%.4f" %
          (o[0], o[1], o[2], o[3], o[4][0], o[4][1], o[4][2], o[4][3], o[5][2], o[5][3], o[6]))
if len(overlaps) > 100:
    print("  ... and", len(overlaps) - 100, "more")
print("RESULT:", "FAIL_OVERLAP" if overlaps else "PASS")
