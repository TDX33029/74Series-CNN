import json, os, shutil, sys

AUTH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".work", "auth"))
P = os.path.join(AUTH, "B04R_build.json")
M = os.path.join(AUTH, "B04_model.json")
shutil.copy2(P, P + ".bak_before_targeted_edit")
build = json.load(open(P, encoding="utf-8"))
model = json.load(open(M, encoding="utf-8"))
b1, b2 = build["boards"][0], build["boards"][1]

DEL = {"R127", "R134", "R141"}
MOVE = ["R126", "R135", "R140", "R146"]
# 明确按原始模型引脚重接；R146 在旧 build 里被错记为 GND，这里纠正为 +5V
PINS = {
    "R126": {"1": "+5V", "2": "LEDPWR_A"},
    "R135": {"1": "+5V", "2": "LEDPWR_A"},
    "R140": {"1": "+5V", "2": "LEDPWR_A"},
    "R146": {"1": "+5V", "2": "LEDPWR_A"},
}
ANCHOR = {"R126": "LED23", "R135": "LED46", "R140": "LED48", "R146": "LED51"}

# 1) 从 b1 back 删除/移出
keep = []
moved_items = {}
for it in b1["back"]:
    r = it["ref"]
    if r in DEL:
        continue
    if r in MOVE:
        moved_items[r] = it
        continue
    keep.append(it)
b1["back"] = keep
for r in set(DEL) | set(MOVE):
    if r not in moved_items and r not in DEL:
        raise SystemExit("missing b1 back item " + r)

# 2) 从 b1 nets 移除这些 ref 的全部引脚；保留空 LEDPWR_A 网（J1 pin40 标签仍需要）
for nm in list(b1["nets"].keys()):
    b1["nets"][nm] = [m for m in b1["nets"][nm] if m[0] not in (DEL | set(MOVE))]
if "LEDPWR_A" not in b1["nets"]:
    b1["nets"]["LEDPWR_A"] = []

# 3) 把 4 个电阻加入 b2 back
for r in MOVE:
    it = dict(moved_items[r])
    it["anchor_led"] = ANCHOR[r]
    b2["back"].append(it)

# 4) b2 nets 加入 4 个电阻的引脚
for r in MOVE:
    for pin, nm in PINS[r].items():
        if nm not in b2["nets"]:
            b2["nets"][nm] = []
        b2["nets"][nm].append([r, pin])

# 去重
for b in (b1, b2):
    for nm in list(b["nets"].keys()):
        seen = set()
        out = []
        for m in b["nets"][nm]:
            k = tuple(m)
            if k in seen:
                continue
            seen.add(k)
            out.append(m)
        b["nets"][nm] = out

json.dump(build, open(P, "w", encoding="utf-8", newline="\n"),
          ensure_ascii=False, indent=1)
print("b1 front/back", len(b1["front"]), len(b1["back"]))
print("b2 front/back", len(b2["front"]), len(b2["back"]))
for r in MOVE:
    print(r, "in b2", any(x["ref"] == r for x in b2["back"]), PINS[r])
print("b1 LEDPWR_A", b1["nets"].get("LEDPWR_A"))
print("b2 LEDPWR_A", b2["nets"].get("LEDPWR_A"))
