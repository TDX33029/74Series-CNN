#!/usr/bin/env python3
"""Generate preview.svg for B10-1_ARGMAX full A+B layout."""
import json, sys, re

dump = json.load(open(sys.argv[1], encoding="utf-8"))
layout = json.load(open(sys.argv[2], encoding="utf-8"))
outf = sys.argv[3]

comps = {c["des"]: c for c in dump["comps"]}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or "")
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

SC = 0.30
OX, OY = 70, 50
W = int(3937*SC) + 140
H = int(3228*SC) + 110

def tx(x): return OX + x*SC
def ty(y): return OY + (-y)*SC

out = []
out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
out.append('<rect width="100%" height="100%" fill="#0d1117"/>')
out.append('<title>B10-1_ARGMAX 阶段A+B 布局预览</title>')
out.append(f'<rect x="{tx(0):.1f}" y="{ty(0):.1f}" width="{3937*SC:.1f}" height="{3228*SC:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>')
out.append(f'<text x="{W/2:.0f}" y="24" fill="#c9d1d9" font-size="16" text-anchor="middle">B10-1_ARGMAX · 28U / 36LED / 35Q / 70R / 1RP · 板框3937x3228mil（板框/J固定未动）</text>')

COLCOL = ["#58a6ff", "#3fb950", "#d29922", "#bc8cff", "#f778ba", "#39c5cf", "#ff7b72", "#a5d6ff"]

def rect_body(des, v, fill, stroke, label, fs=9):
    c = comps[des]
    L, Wd = fpLW(c.get("fp"))
    if L:
        rot = abs(v["rot"]) % 180
        w, h = (Wd, L) if rot == 90 else (L, Wd)
    else:
        b = c.get("bbox", {})
        w = b.get("maxX",0)-b.get("minX",0); h = b.get("maxY",0)-b.get("minY",0)
        if abs(v["rot"]) % 180 == 90: w, h = h, w
    x0, y0 = tx(v["x"]-w/2), ty(v["y"]+h/2)
    rw, rh = w*SC, h*SC
    out.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="{fill}33" stroke="{stroke}" stroke-width="0.7"/>')
    if rw > 12 and rh > 8:
        out.append(f'<text x="{x0+rw/2:.1f}" y="{y0+rh/2:.1f}" fill="#e6edf3" font-size="{fs}" text-anchor="middle" dominant-baseline="middle">{label}</text>')

# fixed J
for c in dump["comps"]:
    if c["des"].startswith("J") and not c["des"].startswith("LED"):
        b = c["bbox"]
        x0,y0 = tx(b["minX"]), ty(b["maxY"])
        rw,rh = (b["maxX"]-b["minX"])*SC, (b["maxY"]-b["minY"])*SC
        out.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="#484f5833" stroke="#8b949e" stroke-width="1"/>')
        out.append(f'<text x="{x0+rw/2:.1f}" y="{y0+rh/2:.1f}" fill="#c9d1d9" font-size="8" text-anchor="middle" dominant-baseline="middle">J</text>')

# U by column
colX = {}
for des, v in layout.items():
    if des.startswith("U"):
        colX.setdefault(round(v["x"]), []).append(des)
cols = sorted(colX)
for i, cx in enumerate(cols):
    col = colX[cx]
    color = COLCOL[i % len(COLCOL)]
    for des in col:
        rect_body(des, layout[des], color, color, des[1:])

# LED front (layer1) — small circles/rects
for des, v in layout.items():
    if des.startswith("LED"):
        x, y = tx(v["x"]), ty(v["y"])
        fill = "#f85149" if des.startswith("LEDP") else "#ff7b72"
        out.append(f'<rect x="{x-1.5:.1f}" y="{y-5:.1f}" width="3" height="10" fill="{fill}"/>')

# Q/R/RP back (layer2)
for des, v in layout.items():
    if des.startswith("Q"):
        rect_body(des, v, "#3fb950", "#3fb950", des[1:], 7)
    elif des.startswith("R") and not des.startswith("RP"):
        rect_body(des, v, "#d29922", "#d29922", "", 6)
    elif des.startswith("RP"):
        rect_body(des, v, "#bc8cff", "#bc8cff", des, 7)

# legend
ly = H - 28
out.append(f'<text x="{OX}" y="{ly}" fill="#58a6ff" font-size="11">■ U (正面 layer1, rot90, 8列)</text>')
out.append(f'<text x="{OX+230}" y="{ly}" fill="#ff7b72" font-size="11">▮ LED (正面 layer1, rot0, x≈3846)</text>')
out.append(f'<text x="{OX+520}" y="{ly}" fill="#3fb950" font-size="11">■ Q (背面 layer2)</text>')
out.append(f'<text x="{OX+690}" y="{ly}" fill="#d29922" font-size="11">■ R (背面 layer2)</text>')
out.append(f'<text x="{OX+850}" y="{ly}" fill="#bc8cff" font-size="11">■ RP</text>')
out.append('</svg>')

open(outf, "w", encoding="utf-8").write("\n".join(out))
print(f"wrote {outf} ({W}x{H})")
