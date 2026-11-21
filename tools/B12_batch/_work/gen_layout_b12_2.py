#!/usr/bin/env python3
"""生成 B12-2_HOSTIO 完整阶段A+B layout.json（纯离线）。
阶段A: 2片U(PDIP-20) 2列 rot90。
阶段B: 21 LED 单列x=3845.5 节距122/跨组192；20 Q + 40标准R 按网表配对同y；
        多余4R(R10017-10020)按连通关系(与LED_LED_*基极R共net)放同y x=3380；
        RP1与LEDP1同y；4个TH指示灯D10002-10005按连通放LED_LED_*同y x=1200
        (否则板外越界,strict_check必FAIL)。
"""
import json

L = {}

def put(des, x, y, rot, layer):
    assert des not in L, des
    L[des] = {"x": float(x), "y": float(y), "rot": rot, "layer": layer}

# ---------- 阶段A: U (2片, 2列, 全rot90, layer1) ----------
# 列距400mil, 跨列焊盘水平净距约21.8mil(>=10); U10003排针连接18网(多)靠左列
put("U10003", 420, -1992, 90, 1)   # 理想y -1992
put("U10008", 820, -1732, 90, 1)   # 理想y -1732

# ---------- 阶段B: LED 21个, x=3845.5, rot=0, layer1 ----------
# 从上到下: 数据8 -> 控制12 -> 电源1; 组内122, 跨组192
LED_Y = {}
data = ["LED_LOAD_DATA0", "LED_LOAD_DATA1", "LED_LOAD_DATA2", "LED_LOAD_DATA3",
        "LED_LOAD_DATA4", "LED_LOAD_DATA5", "LED_LOAD_DATA6", "LED_LOAD_DATA7"]
ctrl = ["LED_BUSY", "LED_DONE", "LED_ERROR", "LED_RESULT_VALID",
        "LED_LED_BUSY", "LED_LED_DONE", "LED_LED_ERROR", "LED_LED_RESULT_VALID",
        "LED_ST_BUSY", "LED_ST_DONE", "LED_ST_ERROR", "LED_ST_RESULT_VALID"]
y = -560.0
for d in data:
    LED_Y[d] = y; y -= 122
y -= (192 - 122)  # 跨组距192 (已减122, 再减70)
for d in ctrl:
    LED_Y[d] = y; y -= 122
y -= (192 - 122)
LED_Y["LEDP1"] = y
assert LED_Y["LEDP1"] == -3140.0, LED_Y["LEDP1"]
for d, yy in LED_Y.items():
    put(d, 3845.5, yy, 0, 1)

# ---------- 阶段B: Q 20个 (每非电源LED同y, x=3535, rot90, layer2) ----------
# 配对来自网表: LED阴极$4N net <-> Q pin; Q基极$4N net <-> 信号R
Q_OF = {
    "LED_LOAD_DATA0": "Q12010", "LED_LOAD_DATA1": "Q12011",
    "LED_LOAD_DATA2": "Q12012", "LED_LOAD_DATA3": "Q12013",
    "LED_LOAD_DATA4": "Q12014", "LED_LOAD_DATA5": "Q12015",
    "LED_LOAD_DATA6": "Q12016", "LED_LOAD_DATA7": "Q20057",
    "LED_BUSY": "Q20063", "LED_DONE": "Q20064",
    "LED_ERROR": "Q20065", "LED_RESULT_VALID": "Q20069",
    "LED_LED_BUSY": "Q20070", "LED_LED_DONE": "Q20071",
    "LED_LED_ERROR": "Q20072", "LED_LED_RESULT_VALID": "Q20073",
    "LED_ST_BUSY": "Q20074", "LED_ST_DONE": "Q20075",
    "LED_ST_ERROR": "Q20076", "LED_ST_RESULT_VALID": "Q20077",
}
assert len(Q_OF) == 20 and len(set(Q_OF.values())) == 20
for led, q in Q_OF.items():
    put(q, 3535, LED_Y[led], 90, 2)

# ---------- 阶段B: R 标准40个 (每非电源LED 2个, x=3603(+VLED)/3467(信号), rot90, layer2) ----------
RV_OF = {  # +VLED 限流电阻 -> x=3603
    "LED_LOAD_DATA0": "R12019", "LED_LOAD_DATA1": "R12021",
    "LED_LOAD_DATA2": "R12023", "LED_LOAD_DATA3": "R12025",
    "LED_LOAD_DATA4": "R12027", "LED_LOAD_DATA5": "R12029",
    "LED_LOAD_DATA6": "R12031", "LED_LOAD_DATA7": "R30113",
    "LED_BUSY": "R30125", "LED_DONE": "R30127",
    "LED_ERROR": "R30129", "LED_RESULT_VALID": "R30137",
    "LED_LED_BUSY": "R30139", "LED_LED_DONE": "R30141",
    "LED_LED_ERROR": "R30143", "LED_LED_RESULT_VALID": "R30145",
    "LED_ST_BUSY": "R30147", "LED_ST_DONE": "R30149",
    "LED_ST_ERROR": "R30151", "LED_ST_RESULT_VALID": "R30153",
}
RS_OF = {  # 信号/基极电阻 -> x=3467
    "LED_LOAD_DATA0": "R12020", "LED_LOAD_DATA1": "R12022",
    "LED_LOAD_DATA2": "R12024", "LED_LOAD_DATA3": "R12026",
    "LED_LOAD_DATA4": "R12028", "LED_LOAD_DATA5": "R12030",
    "LED_LOAD_DATA6": "R12032", "LED_LOAD_DATA7": "R30114",
    "LED_BUSY": "R30126", "LED_DONE": "R30128",
    "LED_ERROR": "R30130", "LED_RESULT_VALID": "R30138",
    "LED_LED_BUSY": "R30140", "LED_LED_DONE": "R30142",
    "LED_LED_ERROR": "R30144", "LED_LED_RESULT_VALID": "R30146",
    "LED_ST_BUSY": "R30148", "LED_ST_DONE": "R30150",
    "LED_ST_ERROR": "R30152", "LED_ST_RESULT_VALID": "R30154",
}
assert len(RV_OF) == 20 and len(set(RV_OF.values())) == 20
assert len(RS_OF) == 20 and len(set(RS_OF.values())) == 20
assert not (set(RV_OF.values()) & set(RS_OF.values()))
for led, r in RV_OF.items():
    put(r, 3603, LED_Y[led], 90, 2)
for led, r in RS_OF.items():
    put(r, 3467, LED_Y[led], 90, 2)

# ---------- 多余4R: 按连通放同y (x=3380) ----------
# R10017 net=/B12_S10_TOP_IO/LED_BUSY 与 R30140(LED_LED_BUSY基极R)共net, D10002同net
# R10018 -> LED_LED_DONE(D10003,R30142); R10019 -> LED_LED_RESULT_VALID(D10004,R30146)
# R10020 -> LED_LED_ERROR(D10005,R30144)
EXTRA_R = {
    "R10017": "LED_LED_BUSY", "R10018": "LED_LED_DONE",
    "R10019": "LED_LED_RESULT_VALID", "R10020": "LED_LED_ERROR",
}
for r, led in EXTRA_R.items():
    put(r, 3380, LED_Y[led], 90, 2)

# ---------- RP1: 与LEDP1同y, x=3535(远离LED列) ----------
put("RP1", 3535, LED_Y["LEDP1"], 90, 2)

# ---------- 4个TH指示灯: 按连通放LED_LED_*同y, x=1200(板内空白区,避免越界) ----------
D_OF = {
    "D10002": "LED_LED_BUSY", "D10003": "LED_LED_DONE",
    "D10004": "LED_LED_RESULT_VALID", "D10005": "LED_LED_ERROR",
}
for d, led in D_OF.items():
    put(d, 1200, LED_Y[led], 0, 1)

OUT = "tools/B12_batch/plans/B12-2_HOSTIO/layout.json"
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(L, f, ensure_ascii=False, indent=1)
print("wrote", OUT, "entries=", len(L))
from collections import Counter
def t(d):
    if d.startswith("LED"): return "LED"
    if d.startswith("RP"): return "RP"
    if d.startswith("R"): return "R"
    if d.startswith("Q"): return "Q"
    if d.startswith("U"): return "U"
    if d.startswith("D1"): return "D"
    return "?"
print("types:", dict(Counter(t(k) for k in L)))
