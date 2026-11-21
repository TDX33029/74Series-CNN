# -*- coding: utf-8 -*-
"""B06-3_CONV2 离线摆放规划生成器（不碰EDA）。
所有几何均从数据包实测焊盘推导；旋转矩阵与 tools/offline_verify.py 一致。
"""
import json, math
from collections import defaultdict

BD_PATH = r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/data/B06-3_board.json"
OUT_PATH = r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/B06-3_CONV2/plan.json"

bd = json.load(open(BD_PATH, encoding="utf-8"))
comps = {c["des"]: c for c in bd["comps"]}
PCB_UUID = bd["uuid"]

def rot_xy(dx, dy, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (dx * c + dy * s, -dx * s + dy * c)

def pad_half(w, h, deg):
    d = abs(((deg % 180) + 180) % 180)
    if d < 45 or d > 135:
        return w / 2.0, h / 2.0
    return h / 2.0, w / 2.0

def chip_geom(des, new_rot):
    """返回芯片在 new_rot 下相对中心的焊盘几何：
    hl(半长=max|rely'|), up_phy/down_phy(顶端/底端焊盘y半宽), hs(半跨=max|relx'|),
    phx(焊盘x半宽最大值), fullw(焊盘全宽最大值), top/bottom pad edge offsets."""
    c = comps[des]
    dxr = new_rot - c["rot"]
    hl = 0.0; hs = 0.0; up_phy = 0.0; down_phy = 0.0; phx = 0.0; fullw = 0.0
    top_row_y = None; bot_row_y = None
    for p in c["pins"]:
        relx, rely = p["x"] - c["x"], p["y"] - c["y"]
        if abs(dxr) > 0.01:
            relx, rely = rot_xy(relx, rely, dxr)
        pxh, pyh = pad_half(p["pad"][1], p["pad"][2], p.get("rot", 0) + dxr)
        hs = max(hs, abs(relx)); hl = max(hl, abs(rely))
        phx = max(phx, pxh); fullw = max(fullw, 2 * pxh)
        if rely > 0:
            up_phy = max(up_phy, pyh)
        elif rely < 0:
            down_phy = max(down_phy, pyh)
        else:  # 单列焊盘（如竖直R）——按上下对称处理
            up_phy = max(up_phy, pyh); down_phy = max(down_phy, pyh)
    return dict(hl=hl, hs=hs, up_phy=up_phy, down_phy=down_phy, phx=phx, fullw=fullw)

placements = []

# ============ 1. 芯片 8 列（rot=90, layer=1）============
# 信号流: C1 输入/输出寄存 + REQ_Q; C2 输出mux + req状态; C3-C6 加法器链+ACC寄存器(寄存器夹在两个权重8加法器之间)+取高字节;
# C7 MAC/PSUM; C8 requant SAT/QVAL
COLUMNS = [
    ["U8123", "U8122", "U15011"],                      # C1 aaa
    ["U8120", "U8121", "U15006", "U15013"],            # C2 bbcc
    ["U8104", "U8112", "U8105", "U15004"],             # C3
    ["U8106", "U8113", "U8107", "U15003"],             # C4
    ["U8108", "U8114", "U8109", "U15001"],             # C5
    ["U8110", "U8115", "U8111", "U15002"],             # C6
    ["U8100", "U8101", "U8102", "U8103"],              # C7 MAC
    ["U15007", "U15008", "U15009", "U15010"],          # C8
]
MARGIN_X = 10.0   # 列间余量 10~15
GAP_Y = 80.0      # 列内中心距 = hl上+hl下+80
TOP_MARGIN = 12.5
J_RIGHT_PAD_EDGE = 176.5
X1_LEFT_CLEAR = 6.0   # 与排针右焊盘缘的边距

geoms = {des: chip_geom(des, 90) for col in COLUMNS for des in col}

# 列几何: hs_col, fullw_col
col_hs = [max(geoms[d]["hs"] for d in col) for col in COLUMNS]
col_fw = [max(geoms[d]["fullw"] for d in col) for col in COLUMNS]
col_phx = [max(geoms[d]["phx"] for d in col) for col in COLUMNS]

# x 坐标
x1 = J_RIGHT_PAD_EDGE + X1_LEFT_CLEAR + col_hs[0] + col_phx[0] + 5.0
xs = [x1]
for i in range(1, len(COLUMNS)):
    pitch = col_hs[i-1] + col_hs[i] + max(col_fw[i-1], col_fw[i]) + 6.0 + MARGIN_X
    xs.append(xs[-1] + pitch)

# y 坐标（各列顶对齐，顶焊盘缘 = -TOP_MARGIN）
for ci, col in enumerate(COLUMNS):
    g0 = geoms[col[0]]
    cy = -(TOP_MARGIN + g0["hl"] + g0["up_phy"])
    for des in col:
        g = geoms[des]
        placements.append({"des": des, "x": round(xs[ci], 2), "y": round(cy, 2), "rot": 90, "layer": 1})
        nxt = col[col.index(des) + 1] if col.index(des) + 1 < len(col) else None
        if nxt:
            cy = cy - (g["hl"] + geoms[nxt]["hl"] + GAP_Y)

# ============ 2. LED 单列（rot=0, layer=1, x=3845.5）============
LED_X = 3845.5
PITCH = 122.0
GROUP_GAP = 70.0   # 跨组中心距 = 122 + 70 = 192

led_all = sorted(d for d in comps if d.startswith("LED"))
power = [d for d in led_all if d.startswith("LEDP")]
def is_ctrl(name):
    if name.startswith("LEDP"):
        return False
    s = name.replace("LED_", "", 1).upper()   # ACC10 / RQ_HIGH / RQ_HIGH_L0_0 / DATA1 ...
    if s.startswith("RQ_HIGH_L"):             # 7位数值位(L0_0..L0_6) → 数据
        return False
    if any(k in s for k in ("ACC", "BUSY", "RQ_HIGH", "CLK", "RST", "DONE", "READY", "ERROR", "REQ", "LOAD")):
        return True
    if s.startswith("DATA"):
        return False
    return False
control = [d for d in led_all if is_ctrl(d)]
data = [d for d in led_all if d not in power and d not in control]
assert len(power) + len(control) + len(data) == len(led_all), (power, control, data)

# 从下往上（y 更负 → 向 0 递增）：电源 → 控制 → 数据
led_y = {}
y = -3140.0
first_group = True
for grp in (power, control, data):
    for i, des in enumerate(grp):   # 组内按位号排序（led_all 已排序）
        if first_group and i == 0:
            y = -3140.0
        elif i == 0:
            y = prev_y + (PITCH + GROUP_GAP)
        else:
            y = prev_y + PITCH
        led_y[des] = y
        prev_y = y
    first_group = False

for des, yy in led_y.items():
    placements.append({"des": des, "x": LED_X, "y": round(yy, 2), "rot": 0, "layer": 1})

# ============ 3. 背面 Q/R/RP 模块行（layer=2, rot=90）============
Q_X, R1K_X, R10K_X = 3565.0, 3480.0, 3390.0
# 电气闭包建模块: LED pad nets <-> Q/R pad nets
led_nets = {d: set(p["net"] for p in comps[d]["pins"]) for d in led_all}
q_by_net = {}
for des, c in comps.items():
    if des.startswith("Q"):
        for p in c["pins"]:
            q_by_net.setdefault(p["net"], []).append((des, p["n"]))
r_by_net = {}
for des, c in comps.items():
    if des.startswith("R") and not des.startswith("RP"):
        for p in c["pins"]:
            r_by_net.setdefault(p["net"], []).append((des, p["n"]))

module_map = {}   # led -> dict(q=, r1k=, r10k=)
used_q, used_r = set(), set()
for d in led_all:
    nets = led_nets[d]
    if d.startswith("LEDP"):
        rp = [c for c in comps if c.startswith("RP")
              and any(p["net"] in nets for p in comps[c]["pins"])]
        assert len(rp) == 1, (d, rp)
        module_map[d] = {"rp": rp[0]}
        continue
    # Q: 其 pin3(pin 接 LED 阳极侧网络) 或任一 pad 在 LED nets 中
    qs = set()
    for n in nets:
        for qd, pn in q_by_net.get(n, []):
            qs.add(qd)
    qs -= used_q
    assert len(qs) == 1, (d, qs)
    q = qs.pop(); used_q.add(q)
    qbase = [p["net"] for p in comps[q]["pins"] if p["n"] == "1"][0]
    # R1k: pin1=+VLED, pin2 在 LED nets
    def pin_net(rd, pn):
        return [p["net"] for p in comps[rd]["pins"] if p["n"] == pn][0]
    r1ks = [rd for n in nets for rd, pn in r_by_net.get(n, [])
            if pn == "2" and pin_net(rd, "1") == "+VLED" and rd not in used_r]
    assert len(r1ks) == 1, (d, r1ks)
    r1k = r1ks[0]; used_r.add(r1k)
    # R10k: pin1 = Q base net
    r10ks = [rd for rd, pn in r_by_net.get(qbase, []) if pn == "1" and rd not in used_r]
    assert len(r10ks) == 1, (d, qbase, r10ks)
    r10k = r10ks[0]; used_r.add(r10k)
    module_map[d] = {"q": q, "r1k": r1k, "r10k": r10k}

assert used_q == {d for d in comps if d.startswith("Q")}, used_q ^ {d for d in comps if d.startswith("Q")}
assert used_r == {d for d in comps if d.startswith("R") and not d.startswith("RP")}

for d, yy in led_y.items():
    m = module_map[d]
    if "rp" in m:
        placements.append({"des": m["rp"], "x": R1K_X, "y": round(yy, 2), "rot": 90, "layer": 2})
    else:
        placements.append({"des": m["q"],   "x": Q_X,    "y": round(yy, 2), "rot": 90, "layer": 2})
        placements.append({"des": m["r1k"], "x": R1K_X,  "y": round(yy, 2), "rot": 90, "layer": 2})
        placements.append({"des": m["r10k"],"x": R10K_X, "y": round(yy, 2), "rot": 90, "layer": 2})

# ============ 4. 覆盖检查 ============
need = {d for d in comps if not d.startswith("J")}
got = {p["des"] for p in placements}
assert need == got, ("missing", need - got, "extra", got - need)
assert len(placements) == len(need)

plan = {
    "board": "B06-3_CONV2",
    "pcbUuid": PCB_UUID,
    "placements": placements,
    "ledGroups": {"power": power, "control": control, "data": data},
    "notes": "8列芯片 rot=90；LED 右缘单列 x=3845.5 三组(下→上: 电源/控制/数据)；Q/R/RP 背面 rot=90 模块行与 LED 同 y",
}
json.dump(plan, open(OUT_PATH, "w", encoding="utf-8"), indent=1)

# 摘要
print("columns x:", [round(v, 1) for v in xs])
print("chip right pad edge:", round(max(xs[i] + col_hs[i] + col_phx[i] for i in range(8)), 1))
print("LED ys:", {k: round(v, 1) for k, v in sorted(led_y.items(), key=lambda kv: kv[1])})
print("modules:", len([m for m in module_map if "q" in module_map[m]]), "Q-rows + 1 RP row")
print("total placements:", len(placements))
