"""Bottleneck detection on large copper polygons using medial-axis distance transform.
Usage: python -I bottleneck_scan.py --masks <npy> --out <json> [--res 0.05]
"""
import argparse, json, os
import numpy as np, cv2
from scipy import ndimage

AP = argparse.ArgumentParser()
AP.add_argument("--masks", required=True)
AP.add_argument("--out", required=True)
AP.add_argument("--res", type=float, default=0.05)
AP.add_argument("--meta", required=True, help="audit json for layer names / origin")
a = AP.parse_args()

masks = np.load(a.masks)  # (6,H,W)
meta = json.load(open(a.meta, encoding="utf-8"))
names = ["Top", "Inner1", "Inner2", "Inner3", "Inner4", "Bottom"]
X0, Y0 = meta["meta"]["origin"]
res = a.res

out = {}
for idx, name in enumerate(names):
    m = masks[idx].astype(np.uint8)
    nlab, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    main = 1 + int(np.argmax(stats[1:, 4]))
    big = (lab == main).astype(np.uint8)
    # EDT on copper, distance = radius of largest inscribed circle
    dist = cv2.distanceTransform(big, cv2.DIST_L2, 5)
    # medial axis ridges via skeletonization (skimage not available -> morphological thinning approximation)
    # use local maxima of distance map as seed of medial axis
    dil = cv2.dilate(dist, np.ones((3,3), np.uint8))
    ridge = (dist >= dil - 1e-6) & (dist > 0)
    ys, xs = np.nonzero(ridge)
    vals = dist[ys, xs] * res  # radius in mm
    # width = 2*radius
    order = np.argsort(vals)
    sel = order[:400]
    pts = []
    for k in sel:
        y, x = int(ys[k]), int(xs[k])
        pts.append(dict(x=round(X0+x*res, 3), y=round(Y0+y*res, 3),
                        radius_mm=round(float(vals[k]), 3), width_mm=round(float(2*vals[k]), 3)))
    # cluster nearby points, group into bottleneck candidates
    candidates = []
    used = np.zeros(len(sel), bool)
    # pts sorted by width; cluster within 1mm radius
    for ii in range(len(sel)):
        if used[ii]: continue
        used[ii] = True
        cluster = [pts[ii]]
        for jj in range(ii+1, len(sel)):
            if used[jj]: continue
            if abs(pts[jj]["x"]-pts[ii]["x"])<1.5 and abs(pts[jj]["y"]-pts[ii]["y"])<1.5:
                used[jj] = True
                cluster.append(pts[jj])
        best = min(cluster, key=lambda p: p["width_mm"])
        candidates.append(dict(x=best["x"], y=best["y"], width_mm=best["width_mm"],
                               n=len(cluster), min_idx=ii))
    candidates.sort(key=lambda c: c["width_mm"])
    # histogram of widths on medial axis
    hist, edges = np.histogram(vals, bins=[0,0.1,0.25,0.5,0.75,1.0,1.5,2,3,5,10,100])
    out[name] = dict(main_area_mm2=round(float(big.sum()*res*res),1),
                     medial_pixels=len(vals),
                     width_hist={f"{edges[i]:g}-{edges[i+1]:g}": int(hist[i]) for i in range(len(hist))},
                     min_width_mm=round(float(2*vals.min()),3) if len(vals) else None,
                     candidates=candidates[:20])

json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Wrote", a.out)
for name, v in out.items():
    print(name, "min width", v["min_width_mm"], "bins", {k:c for k,c in v["width_hist"].items() if c})
