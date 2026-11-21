import json, os, re, collections

DATA = r"D:\Document\tempPrj\74Series-CNN\tools\B04_batch\data"
BOARDS = ["B04-1_CONV1","B04-2_CONV1","B04-3_CONV1","B04-4_CONV1","B04-5_CONV1","B04-6_CONV1"]

def led_group(des):
    if des.startswith('LEDP'): return 'POWER'
    m = re.match(r'LED_([A-Z]+)', des)
    if m: return m.group(1)
    return 'OTHER'

def main():
    for b in BOARDS:
        d = json.load(open(os.path.join(DATA,b+"_board.json"),encoding='utf-8'))
        comps = d['comps']
        leds = [c for c in comps if c['des'].startswith('LED')]
        byg = collections.defaultdict(list)
        for c in leds: byg[led_group(c['des'])].append(c)
        print("="*60)
        print("BOARD", b)
        # LED groups
        gsummary = {}
        for g, cs in byg.items():
            ys = sorted([c['y'] for c in cs], reverse=True)
            gsummary[g] = (len(cs), ys[0] if ys else None, ys[-1] if ys else None)
            print("  LED group %-8s n=%2d  y_top=%s y_bottom=%s  x_set=%s rot=%s layer=%s" % (
                g, len(cs), ys[0] if ys else None, ys[-1] if ys else None,
                sorted(set(c['x'] for c in cs)), sorted(set(c['rot'] for c in cs)),
                sorted(set(c['layer'] for c in cs))))
        # pitch per group (desc y)
        for g, cs in byg.items():
            ys = sorted(set(c['y'] for c in cs), reverse=True)
            diffs = [round(ys[i]-ys[i+1],2) for i in range(len(ys)-1)]
            print("    %s pitch diffs=%s" % (g, diffs))
        # Q/R/RP layer distribution
        for pref in ['Q','R','RP','J']:
            cs = [c for c in comps if c['des'].startswith(pref) and not (pref=='R' and c['des'].startswith('RP'))]
            layers = collections.Counter(c['layer'] for c in cs)
            rots = collections.Counter(c['rot'] for c in cs)
            print("  %-3s n=%2d layers=%s rots=%s" % (pref, len(cs), dict(layers), dict(rots)))
        # module pairing: for each non-power LED, Q & R within dy<=35
        nonpower=[c for c in leds if not c['des'].startswith('LEDP')]
        qs=[c for c in comps if c['des'].startswith('Q')]
        rs=[c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')]
        rps=[c for c in comps if c['des'].startswith('RP')]
        miss=[]
        for led in nonpower:
            hasq = any(abs(q['y']-led['y'])<=40 for q in qs)
            hasr = any(abs(r['y']-led['y'])<=40 for r in rs)
            if not (hasq and hasr): miss.append((led['des'],led['y'],hasq,hasr))
        print("  module pairing(nonpower LED with same-y Q+R): missing=%d %s" % (len(miss), miss[:8]))
        # power LED pairing with RP or R
        for led in [c for c in leds if c['des'].startswith('LEDP')]:
            rp = any(abs(r['y']-led['y'])<=40 for r in rps)
            rr = any(abs(r['y']-led['y'])<=40 for r in rs)
            print("  POWER LED %s y=%s  same-y RP=%s R=%s" % (led['des'],led['y'],rp,rr))

if __name__=="__main__":
    main()
