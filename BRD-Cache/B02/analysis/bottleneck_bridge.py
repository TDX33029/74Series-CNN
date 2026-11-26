"""Detect true bottleneck bridges in full-board copper planes.
- For each layer, find main copper component (largest CC).
- Morphological opening with radius R mm removes all copper necks narrower than 2R.
- Removed pixels are labelled; components that, when removed, split the main plane
  into multiple large pieces are reported as bottlenecks.
- Also infer net assignment: sample annular ring around each power pin and measure
  fraction of pixels belonging to the main plane on each layer.
Run: python -I bottleneck_bridge.py --masks ... --meta ... --probe ... --out ...
"""
import argparse, json, os, math
import numpy as np, cv2

AP = argparse.ArgumentParser()
AP.add_argument("--masks", required=True)
AP.add_argument("--audit", required=True)
AP.add_argument("--probe", required=True)
AP.add_argument("--out", required=True)
AP.add_argument("--radius", type=float, default=1.0)
a = AP.parse_args()

masks = np.load(a.masks)
meta = json.load(open(a.audit, encoding="utf-8"))
probe = json.load(open(a.probe, encoding="utf-8"))
RES = meta["meta"]["res"]
X0, Y0 = meta["meta"]["origin"]
H, W = masks.shape[1:]
names = ["Top","Inner1","Inner2","Inner3","Inner4","Bottom"]
fi = {n:i for i,n in enumerate(probe["pins"]["fields"])}
rows = probe["pins"]["rows"]
nets = ["+5V","+VLED","GND"]

# ring offsets in pixels (r=1.2..2.0 mm around pad center)
r1, r2 = int(1.2/RES), int(2.2/RES)
ring = [(dy,dx) for dy in range(-r2,r2+1) for dx in range(-r2,r2+1)
        if r1*r1 <= dx*dx+dy*dy <= r2*r2]

out = {"necks": {}, "net_layer": {}}
for idx, name in enumerate(names):
    m = masks[idx].astype(np.uint8)
    nl, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    main_id = 1 + int(np.argmax(st[1:,4]))
    main = (lab == main_id).astype(np.uint8)
    rpx = int(round(a.radius/RES))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*rpx+1, 2*rpx+1))
    opened = cv2.morphologyEx(main, cv2.MORPH_OPEN, ker)
    removed = (main & (1-opened)).astype(np.uint8)
    n2, l2, s2, c2 = cv2.connectedComponentsWithStats(removed, 8)
    comps = []
    for comp in range(1, n2):
        area = float(s2[comp,4])*RES*RES
        if area < 0.15: continue
        x,y,w,h,ar = s2[comp]
        px, py = c2[comp]
        # width estimate: min of bbox dimensions adjusted
        width = min(w,h)*RES + 2*a.radius  # opening radius correction
        length = max(w,h)*RES
        # bridge test: remove ONLY this component, see if main plane splits
        test = main.copy()
        test[l2==comp] = 0
        nt, lt, stt, _ = cv2.connectedComponentsWithStats(test, 8)
        big_after = sorted([float(s[4])*RES*RES for s in stt[1:]], reverse=True)
        split = len([x for x in big_after if x > 0.3*float(st[main_id,4])*RES*RES])
        comps.append(dict(x=round(X0+px*RES,3), y=round(Y0+py*RES,3),
                          area_mm2=round(area,3),
                          bbox_mm=[round(x*RES,2), round(y*RES,2), round(w*RES,2), round(h*RES,2)],
                          est_width_mm=round(width,2), length_mm=round(length,2),
                          split_pieces=split))
    comps.sort(key=lambda c: (-c["split_pieces"], c["est_width_mm"]))
    out["necks"][name] = dict(main_area_mm2=round(float(main.sum()*RES*RES),1),
                              opening_radius_mm=a.radius,
                              after_opening_pieces=int(len(np.unique(opened))-1),
                              candidates=comps[:25])

    # net inference from annulus coverage
    ring_stats = {net: [] for net in nets}
    for net in nets:
        for r in rows:
            if r[fi["NET_NAME"]] != net: continue
            x, y = r[fi["PIN_X"]]*0.0254, r[fi["PIN_Y"]]*0.0254
            px, py = int(round((x-X0)/RES)), int(round((y-Y0)/RES))
            if px<r2 or px>=W-r2 or py<r2 or py>=H-r2: continue
            cnt = 0; tot = 0
            for dy,dx in ring:
                tot += 1
                if l2[py+dy,px+dx] == comp and False: pass
                if main[py+dy,px+dx]: cnt += 1
            ring_stats[net].append(cnt/tot)
    out["net_layer"][name] = {net: dict(n=len(v), mean_ring=round(float(np.mean(v)),3) if v else None,
                                        median_ring=round(float(np.median(v)),3) if v else None,
                                        frac_gt50=round(float(np.mean([q>0.5 for q in v])),3) if v else None)
                              for net,v in ring_stats.items()}

json.dump(out, open(a.out,"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("Wrote", a.out)
for name in names:
    v=out["necks"][name]
    print(name,"main",v["main_area_mm2"],"necks:",[(c["x"],c["y"],c["est_width_mm"],c["split_pieces"]) for c in v["candidates"][:8]])
print("\nNET LAYER INFERENCE")
for name in names:
    print(name, {k:v["frac_gt50"] for k,v in out["net_layer"][name].items()},
          {k:v["median_ring"] for k,v in out["net_layer"][name].items()})
