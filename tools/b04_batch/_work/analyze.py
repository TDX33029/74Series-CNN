import json, os, re, collections

DATA = r"D:\Document\tempPrj\74Series-CNN\tools\B04_batch\data"

BOARDS = [
    "B04-1_CONV1", "B04-2_CONV1", "B04-3_CONV1",
    "B04-4_CONV1", "B04-5_CONV1", "B04-6_CONV1",
]

def parse_rect(poly):
    if isinstance(poly, list) and len(poly) >= 5 and poly[0] == 'R':
        x1, y1, x2, y2 = poly[1], poly[2], poly[3], poly[4]
        pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
        return pts, (min(x1,x2), max(x1,x2)), (min(y1,y2), max(y1,y2))
    # fallback: flat list of coords
    pts = []
    if isinstance(poly, list):
        for i in range(0, len(poly)-1, 2):
            try: pts.append((float(poly[i]), float(poly[i+1])))
            except: pass
    if not pts: return [], (None,None), (None,None)
    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
    return pts, (min(xs),max(xs)), (min(ys),max(ys))

def classify(des):
    if des.startswith('LEDP'): return 'LEDP'
    if des.startswith('LED'):  return 'LED'
    if des.startswith('U'):    return 'U'
    if des.startswith('Q'):    return 'Q'
    if des.startswith('RP'):   return 'RP'
    if des.startswith('R'):    return 'R'
    if des.startswith('J'):    return 'J'
    return 'OTHER'

def short(rec):
    nets = sorted(set(p.get('net','') for p in rec.get('pins',[]) if p.get('net')))
    return dict(des=rec['des'], x=rec['x'], y=rec['y'], rot=rec['rot'],
                layer=rec['layer'], fp=rec.get('fp',''), nets=nets)

def main():
    for b in BOARDS:
        d = json.load(open(os.path.join(DATA, b+"_board.json"), encoding='utf-8'))
        comps = d['comps']
        groups = collections.defaultdict(list)
        for c in comps:
            groups[classify(c['des'])].append(c)
        # outline layer 11
        ol = [o for o in d['outline'] if o.get('layer') == 11]
        poly = ol[0]['polygon'] if ol else None
        pts, xr, yr = parse_rect(poly) if poly is not None else ([],(None,None),(None,None))
        # LEDs: combine LED + LEDP, sorted by y desc (top -> bottom in value)
        leds = [short(c) for c in groups['LED']+groups['LEDP']]
        leds_sorted = sorted(leds, key=lambda r: r['y'], reverse=True)
        # y value clusters
        ys = sorted(set(round(r['y'],2) for r in leds), reverse=True)
        # Q/R modules
        qs = sorted([short(c) for c in groups['Q']], key=lambda r:(r['y'],r['x']))
        rs = sorted([short(c) for c in groups['R']], key=lambda r:(r['y'],r['x']))
        rps = sorted([short(c) for c in groups['RP']], key=lambda r:(r['y'],r['x']))
        js  = sorted([short(c) for c in groups['J']], key=lambda r:r['des'])

        out = []
        out.append("="*70)
        out.append("BOARD %s  uuid=%s  doc_type=%s" % (b, d['doc']['uuid'], d['doc']['type']))
        out.append("="*70)
        out.append("OUTLINE layer11 polygon(raw)=%s" % poly)
        out.append("OUTLINE vertices=%d  X_range=%s  Y_range=%s  W=%.2f H=%.2f" % (
            len(pts), xr, yr, (xr[1]-xr[0]) if xr[0] is not None else 0,
            (yr[1]-yr[0]) if yr[0] is not None else 0))
        cnt = {k:len(groups.get(k,[])) for k in ['U','LED','LEDP','Q','R','RP','J','OTHER']}
        out.append("COMP COUNTS U=%d LED=%d(+LEDP=%d) Q=%d R=%d RP=%d J=%d OTHER=%d TOTAL=%d" % (
            cnt['U'],cnt['LED'],cnt['LEDP'],cnt['Q'],cnt['R'],cnt['RP'],cnt['J'],cnt['OTHER'],len(comps)))
        out.append("PADS nPads=%d allPads_len=%d" % (d['nPads'], len(d['allPads'])))
        out.append("")
        out.append("--- LEDs sorted by y desc (value) ---")
        for r in leds_sorted:
            out.append("  %-12s x=%-9s y=%-10s rot=%-4s layer=%-3s nets=%s" % (
                r['des'],r['x'],r['y'],r['rot'],r['layer'],r['nets']))
        out.append("LED distinct y values (desc): %s" % ys)
        # pitch: consecutive differences among non-power LEDs grouped
        nonpower = sorted(set(round(r['y'],2) for r in leds if not r['des'].startswith('LEDP')), reverse=True)
        diffs = [round(nonpower[i]-nonpower[i+1],2) for i in range(len(nonpower)-1)]
        out.append("LED(non-power) y相邻差(desc)=%s" % diffs)
        out.append("")
        out.append("--- J (排针) ---")
        for r in js:
            out.append("  %-12s x=%-9s y=%-10s rot=%-4s layer=%-3s fp=%s" % (
                r['des'],r['x'],r['y'],r['rot'],r['layer'],r['fp']))
        out.append("")
        out.append("--- RP ---")
        for r in rps:
            out.append("  %-12s x=%-9s y=%-10s rot=%-4s layer=%-3s nets=%s" % (
                r['des'],r['x'],r['y'],r['rot'],r['layer'],r['nets']))
        out.append("--- Q modules (by y,x) ---")
        for r in qs:
            out.append("  %-12s x=%-9s y=%-10s rot=%-4s layer=%-3s nets=%s" % (
                r['des'],r['x'],r['y'],r['rot'],r['layer'],r['nets']))
        out.append("--- R modules (by y,x) ---")
        for r in rs:
            out.append("  %-12s x=%-9s y=%-10s rot=%-4s layer=%-3s nets=%s" % (
                r['des'],r['x'],r['y'],r['rot'],r['layer'],r['nets']))

        txt = "\n".join(out)
        print(txt)
        # write baseline: full fixed-object raw values
        base = {
            "board": b,
            "uuid": d['doc']['uuid'],
            "outline": d['outline'],
            "outline_parsed": {"vertices":len(pts),"points":pts,"x_range":xr,"y_range":yr},
            "allPads_count": len(d['allPads']),
            "counts": cnt,
            "fixed_objects": {
                "LED+LEDP": leds_sorted,
                "Q": qs, "R": rs, "RP": rps, "J": js,
            },
        }
        with open(os.path.join(DATA, b+"_baseline.txt"), "w", encoding="utf-8") as f:
            f.write("FIXED-OBJECT BASELINE (阶段1实测, 后续核对未改动用)\n")
            f.write(txt)
            f.write("\n\n--- RAW JSON BASELINE ---\n")
            f.write(json.dumps(base, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
