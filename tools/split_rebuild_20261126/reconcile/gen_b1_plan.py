import json, math, collections, os

AUTH = r".work\auth"
b = json.load(open(os.path.join(AUTH, "B04R_build.json"), encoding="utf-8"))["boards"][0]
g = json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))

# old_ref -> original rot, per source board
src = {}
for bn in range(1, 7):
    d = json.load(open(r"..\b04_batch\data\B04-%d_CONV1_board.json" % bn, encoding="utf-8"))
    for c in d["comps"]:
        src[(("B04-%d_CONV1" % bn), c["des"])] = c

def geom(fp, rot):
    z = g.get(fp)
    if not z:
        raise SystemExit("no geom: %s" % fp)
    if int(rot) % 180 == 90:
        return z["w90"], z["h90"]
    return z["w0"], z["h0"]

def rot_of(x):
    c = src.get((x.get("board"), x.get("old_ref")))
    return int(c.get("rot") or 0) if c else 0

parts = []

# ---- IC 区：x 320..3060，skyline 左下装箱（行装箱在 85% 密度下装不下） ----
ics = [x for x in b["front"] if x["kind"] == "IC"]
ics = sorted(ics, key=lambda x: (-geom(x["fp"], 0)[1], -geom(x["fp"], 0)[0]))
X0, X1, GAP, Y0, YMAX = 320.0, 3060.0, 40.0, 120.0, 3150.0
placed = []   # (x0,y0,x1,y1)
for it in ics:
    w, h = geom(it["fp"], 0)
    cands = [X0] + [r[2] + GAP for r in placed if r[2] + GAP + w <= X1]
    best = None
    for cx in cands:
        yy = Y0
        for r in placed:
            if cx < r[2] + GAP and cx + w > r[0] - GAP:
                yy = max(yy, r[3] + GAP)
        if yy + h <= YMAX and (best is None or (yy, cx) < (best[0], best[1])):
            best = (yy, cx)
    if best is None:
        raise SystemExit("IC 装不下: %s %.0fx%.0f" % (it["ref"], w, h))
    yy, cx = best
    parts.append({"ref": it["ref"], "x": cx + w / 2.0, "y": yy + h / 2.0,
                  "rot": 0, "layer": 1, "w": w, "h": h, "kind": "IC"})
    placed.append((cx, yy, cx + w, yy + h))
ic_bottom = max(r[3] for r in placed)

# ---- LED 右短边单列，节距 150 ----
leds = [x for x in b["front"] if x["kind"] == "LED"]
LED_X = 3750.0
LED_Y0 = 200.0
LED_PITCH = 150.0
led_y = {}
for i, it in enumerate(sorted(leds, key=lambda z: z["ref"])):
    yy = LED_Y0 + i * LED_PITCH
    led_y[it["ref"]] = yy
    w, h = geom(it["fp"], 0)
    parts.append({"ref": it["ref"], "x": LED_X, "y": yy, "rot": 0,
                  "layer": 1, "w": w, "h": h, "kind": "LED"})

# ---- 背面驱动件：与 LED 同 y，右走廊 5 列 ----
backs = b["back"]
by_anchor = collections.defaultdict(list)
for it in backs:
    by_anchor[it.get("anchor_led")].append(it)
extra = [it for it in backs if not it.get("anchor_led")]
BX0 = 3090.0
BCOL = 140.0
for led, items in by_anchor.items():
    yy = led_y.get(led)
    if yy is None:
        continue
    for j, it in enumerate(sorted(items, key=lambda z: z["ref"])):
        if j >= 5:
            raise SystemExit("LED %s 驱动件 %d >5 列" % (led, len(items)))
        rot = rot_of(it)
        w, h = geom(it["fp"], rot)
        xx = BX0 + j * BCOL
        # 列内居中（130 宽）
        parts.append({"ref": it["ref"], "x": xx + w / 2.0, "y": yy,
                      "rot": rot, "layer": 2, "w": w, "h": h, "kind": "BACK"})

# 无 LED 锚点的背面件是电源/LEDPWR 电阻（R126/R127/R134/R135/R140/R141/R146），
# 不是 LED 驱动件，放右走廊顶部空区，绝不压正面 IC。
for k, it in enumerate(extra):
    rot = rot_of(it)
    w, h = geom(it["fp"], rot)
    col, row = k % 5, k // 5
    parts.append({"ref": it["ref"], "x": BX0 + col * 140.0 + w / 2.0,
                  "y": 2900.0 + row * 120.0,
                  "rot": rot, "layer": 2, "w": w, "h": h, "kind": "BACK"})

# ---- 连接器：左短边，pin1 朝下（rot90，原 B04 实测同向） ----
CONN = {"J1": [107.5, 1614.17, 1]}
parts.append({"ref": "J1", "x": 107.5, "y": 1614.17, "rot": 90, "layer": 1,
              "w": 205.0, "h": 3226.0, "kind": "CONN"})

# ---- 重叠自检 ----
def box(p):
    return (p["x"] - p["w"] / 2, p["y"] - p["h"] / 2,
            p["x"] + p["w"] / 2, p["y"] + p["h"] / 2)

bad = []
for i in range(len(parts)):
    for j in range(i + 1, len(parts)):
        a, c = parts[i], parts[j]
        if a["layer"] != c["layer"]:
            continue
        A, C = box(a), box(c)
        gapx = max(A[0] - C[2], C[0] - A[2])
        gapy = max(A[1] - C[3], C[1] - A[3])
        if gapx < 6 and gapy < 6:
            bad.append((a["ref"], c["ref"], round(gapx, 2), round(gapy, 2)))
print("parts", len(parts), "front", sum(1 for p in parts if p["layer"] == 1),
      "back", sum(1 for p in parts if p["layer"] == 2))
print("IC bottom", round(ic_bottom, 1), "LED top", round(LED_Y0 + (len(leds) - 1) * LED_PITCH + 137 / 2, 1))
print("overlaps", len(bad), bad[:10])
for p in parts:
    B = box(p)
    if B[0] < 0 or B[1] < 0 or B[2] > 3937.008 or B[3] > 3228.3465:
        print("OUT", p["ref"], [round(v, 1) for v in B])
json.dump({"parts": parts, "conns": CONN},
          open(os.path.join(AUTH, "B04R_pcb_b1.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("written B04R_pcb_b1.json")
