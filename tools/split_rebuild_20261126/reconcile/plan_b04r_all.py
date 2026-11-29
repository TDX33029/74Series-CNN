import collections
import json
import math
import os
import sys

AUTH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work", "auth")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.path.dirname(ROOT), "b04_batch", "data")
W, H = 3937.008, 3228.3465
GAP = 18.0
Y0, YMAX = 120.0, 3195.0


def load(p):
    return json.load(open(p, encoding="utf-8"))


def norm(n):
    return (n or "").split("::")[-1].lstrip("$")


def geom_of(g, fp, rot):
    z = g.get(fp)
    if not z:
        raise SystemExit("no geom " + fp)
    return (z["w90"], z["h90"]) if int(rot) % 180 == 90 else (z["w0"], z["h0"])


def build_led_meta():
    """(source board, functional LED name) -> (group, original y)"""
    meta = {}
    for bn in range(1, 7):
        board = "B04-%d_CONV1" % bn
        d = load(os.path.join(DATA, board + "_board.json"))
        leds = sorted([c for c in d["comps"] if c["des"].startswith("LED")],
                      key=lambda z: (z["bbox"]["minY"] + z["bbox"]["maxY"]) / 2.0)
        ys = [(c["bbox"]["minY"] + c["bbox"]["maxY"]) / 2.0 for c in leds]
        gaps = [i for i in range(len(ys) - 1) if abs(ys[i + 1] - ys[i]) > 150]
        for i, c in enumerate(leds):
            grp = 0 if i <= gaps[0] else (1 if i <= gaps[1] else 2)
            meta[(board, c["des"])] = (grp, ys[i])
    return meta


def led_name_map():
    """(source board, old_ref) -> functional name, by matching the two pad nets."""
    func = {}
    for bn in range(1, 7):
        board = "B04-%d_CONV1" % bn
        d = load(os.path.join(DATA, board + "_board.json"))
        for c in d["comps"]:
            if c["des"].startswith("LED"):
                nets = tuple(sorted(norm(p.get("net")) for p in c.get("pins", [])))
                func[(board, nets)] = c["des"]
    m = load(os.path.join(AUTH, "B04_model.json"))
    out = {}
    for dev, pins in zip(m["devices"], m["dev_pins"]):
        if dev.get("kind") != "LED":
            continue
        nets = tuple(sorted(norm(v) for v in pins.values()))
        fn = func.get((dev["board"], nets))
        if not fn:
            # 无串阻的电源 LED，old_ref 就是功能名
            fn = dev["ref"]
        out[(dev["board"], dev["ref"])] = fn
    return out


def shelf(ics, g, x1, blocked, rot=0):
    """行装箱：每行从左往右填，行高取本行最大；遇到背面占位行自动缩右界。"""
    todo = sorted(ics, key=lambda x: (-geom_of(g, x["fp"], rot)[1], -geom_of(g, x["fp"], rot)[0]))
    out = []
    y = Y0
    while todo:
        row = []
        x = 320.0
        for it in list(todo):
            w, h = geom_of(g, it["fp"], rot)
            limit = x1
            for b in blocked:
                if y < b[3] and y + h > b[1]:
                    limit = min(limit, b[0] - 8.0)
            if x + w <= limit:
                row.append((it, x, w, h))
                x += w + GAP
        if not row:
            return None, todo[0]
        rh = max(r[3] for r in row)
        if y + rh > YMAX:
            return None, row[0][0]
        for it, cx, w, h in row:
            out.append({"ref": it["ref"], "x": cx + w / 2.0, "y": y + h / 2.0,
                        "rot": rot, "layer": 1, "w": w, "h": h, "kind": "IC"})
            todo.remove(it)
        y += rh + GAP
    return out, None


def skyline(ics, g, x1, blocked):
    placed = []
    out = []
    for it in sorted(ics, key=lambda x: (-geom_of(g, x["fp"], 0)[1], -geom_of(g, x["fp"], 0)[0])):
        w, h = geom_of(g, it["fp"], 0)
        cands = [320.0] + [r[2] + GAP for r in placed if r[2] + GAP + w <= x1]
        best = None
        for cx in cands:
            yy = Y0
            for r in placed:
                if cx < r[2] + GAP and cx + w > r[0] - GAP:
                    yy = max(yy, r[3] + GAP)
            for r in blocked:  # 背面大块占位
                if cx < r[2] + 8 and cx + w > r[0] - 8:
                    yy = max(yy, r[3] + 8)
            if yy + h <= YMAX and (best is None or (yy, cx) < (best[0], best[1])):
                best = (yy, cx)
        if best is None:
            return None, it
        yy, cx = best
        placed.append((cx, yy, cx + w, yy + h))
        out.append({"ref": it["ref"], "x": cx + w / 2.0, "y": yy + h / 2.0,
                    "rot": 0, "layer": 1, "w": w, "h": h, "kind": "IC"})
    return out, None


def pin_net(bd):
    pn = {}
    for n, v in bd["nets"].items():
        for ref, pin in v:
            pn[(ref, str(pin))] = n
    return pn


def back_slots(items, pn):
    """把某个 LED 的背件排成 [Q, Rled, Rbase] 槽位（缺省补 None）。
    只认真正带信号的 Rbase；只有 GND/AUTO 网的 R 归入 late_extra，不占槽位。
    """
    slot = [None, None, None]
    for it in items:
        if it["kind"] == "Q":
            slot[0] = it
        else:
            nets = [pn.get((it["ref"], str(p)) or (it["ref"], p), "") for p in range(1, 4)]
            if any(n == "+VLED" for n in nets):
                slot[1] = it
            else:
                sig = [n for n in nets if n and n not in ("GND", "+5V", "+VLED")
                       and not n.startswith("AUTO_")]
                if sig and slot[2] is None:
                    slot[2] = it
    return slot


def row_slots(widths, gap):
    out = []
    x = 0.0
    for w in widths:
        out.append(x + w / 2.0)
        x += w + gap
    return out, x


def plan_board(bno, bd, g, meta, nmeta, mode):
    ics = [x for x in bd["front"] if x["kind"] == "IC"]
    leds = [x for x in bd["front"] if x["kind"] == "LED"]
    backs = bd["back"]
    pn = pin_net(bd)
    groups = collections.defaultdict(list)
    for l in leds:
        fn = nmeta.get((l["board"], l["old_ref"]), l["old_ref"])
        grp, oy = meta[(l["board"], fn)]
        groups[grp].append((oy, l))
    for k in groups:
        groups[k].sort(key=lambda z: z[0])

    ledpos = {}
    parts = []
    blocked = []
    late = []
    if mode == "single":
        base = 200.0
        for grp in (0, 1, 2):
            arr = groups.get(grp) or []
            for i, (_oy, l) in enumerate(arr):
                ledpos[l["ref"]] = (3750.0, base + i * 150.0)
            if arr:
                base += (len(arr) - 1) * 150.0 + 220.0
        # 三槽宽度
        wq = geom_of(g, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", 90)[0]
        wr = geom_of(g, "R0402", 90)[0]
        offs, total = row_slots([wq, wr, wr], 6.5)
        BX = 3605.0 - 8.0 - total
        x1 = 3665.0
        for l in leds:
            items = [b for b in backs if b.get("anchor_led") == l["ref"]]
            slot = back_slots(items, pn)
            for it in items:
                if it not in slot:
                    late.append(it)
            y = ledpos[l["ref"]][1]
            for k, it in enumerate(slot):
                if not it:
                    continue
                rot = 90
                w, h = geom_of(g, it["fp"], rot)
                parts.append({"ref": it["ref"], "x": BX + offs[k], "y": y,
                              "rot": rot, "layer": 2, "w": w, "h": h, "kind": "BACK"})
            blocked.append((BX - 8.0, y - 68.0, BX + total + 8.0, y + 68.0))
    else:
        # 双列：每行最多 2 颗 LED，两列同 y；背件分左右两个独立块，互不抢 y。
        base = 180.0
        PITCH = 132.0
        for grp in (0, 1, 2):
            arr = groups.get(grp) or []
            rows = (len(arr) + 1) // 2
            for i, (_oy, l) in enumerate(arr):
                col = 0 if i % 2 == 0 else 1
                ledpos[l["ref"]] = (3756.0 if col == 0 else 3458.5,
                                    base + (i // 2) * PITCH)
            if rows:
                base += (rows - 1) * PITCH + 190.0
        wq = geom_of(g, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", 90)[0]
        wr = geom_of(g, "R0402", 90)[0]
        # 双列：每颗 LED 的 Q + Rled + Rbase 三列平铺，块宽 229.7
        BXR = 3066.0
        BXL = 2830.0
        x1 = 2790.0
        for l in leds:
            items = [b for b in backs if b.get("anchor_led") == l["ref"]]
            slot = back_slots(items, pn)
            for it in items:
                if it not in slot:
                    late.append(it)
            x, y = ledpos[l["ref"]]
            bx = BXR if x > 3600 else BXL
            if slot[0]:
                w, h = geom_of(g, slot[0]["fp"], 90)
                parts.append({"ref": slot[0]["ref"], "x": bx + w / 2.0, "y": y,
                              "rot": 90, "layer": 2, "w": w, "h": h, "kind": "BACK"})
            rx = bx + wq + 6.5 + wr / 2.0
            rx2 = rx + wr + 6.5
            if slot[1]:
                w, h = geom_of(g, slot[1]["fp"], 90)
                parts.append({"ref": slot[1]["ref"], "x": rx, "y": y,
                              "rot": 90, "layer": 2, "w": w, "h": h, "kind": "BACK"})
            if slot[2]:
                w, h = geom_of(g, slot[2]["fp"], 90)
                parts.append({"ref": slot[2]["ref"], "x": rx2, "y": y,
                              "rot": 90, "layer": 2, "w": w, "h": h, "kind": "BACK"})
        blocked = []

    for l in leds:
        x, y = ledpos[l["ref"]]
        w, h = geom_of(g, l["fp"], 0)
        parts.append({"ref": l["ref"], "x": x, "y": y, "rot": 0, "layer": 1,
                      "w": w, "h": h, "kind": "LED"})

    icparts, fail = shelf(ics, g, x1, blocked, 90 if mode == "double" else 0)
    if fail is not None:
        return None, "IC 装不下 %s (%.0fx%.0f, x<=%.0f)" % (
            fail["ref"], geom_of(g, fail["fp"], 0)[0], geom_of(g, fail["fp"], 0)[1], x1)
    parts.extend(icparts)

    extra = [b for b in backs if not b.get("anchor_led")] + late
    for k, it in enumerate(extra):
        w, h = geom_of(g, it["fp"], 90)
        if mode == "single":
            col, row = k % 3, k // 3
            x, y = BX + col * 140.0 + w / 2.0, 2900.0 + row * 120.0
        else:
            # 双列板左余量竖排，避开连接器与 IC 区
            x, y = 244.0, 100.0 + k * 90.0
        parts.append({"ref": it["ref"], "x": x, "y": y, "rot": 90, "layer": 2,
                      "w": w, "h": h, "kind": "BACK"})

    # 连接器
    parts.append({"ref": "J1", "x": 107.5, "y": 1614.173, "rot": 90, "layer": 1,
                  "w": 205.0, "h": 3226.0, "kind": "CONN"})
    return {"parts": parts, "conns": {"J1": [107.5, 1614.173, 1]}}, None


def check(plan):
    errs = []
    for p in plan["parts"]:
        b = (p["x"] - p["w"] / 2, p["y"] - p["h"] / 2,
             p["x"] + p["w"] / 2, p["y"] + p["h"] / 2)
        if b[0] < 0 or b[1] < 0 or b[2] > W or b[3] > H:
            errs.append(("OUT", p["ref"], [round(v, 1) for v in b]))
    for i in range(len(plan["parts"])):
        for j in range(i + 1, len(plan["parts"])):
            a, c = plan["parts"][i], plan["parts"][j]
            if a["layer"] != c["layer"]:
                continue
            A = (a["x"] - a["w"] / 2, a["y"] - a["h"] / 2, a["x"] + a["w"] / 2, a["y"] + a["h"] / 2)
            C = (c["x"] - c["w"] / 2, c["y"] - c["h"] / 2, c["x"] + c["w"] / 2, c["y"] + c["h"] / 2)
            gx = max(A[0] - C[2], C[0] - A[2])
            gy = max(A[1] - C[3], C[1] - A[3])
            if gx < 6 and gy < 6:
                errs.append(("GAP", a["ref"], c["ref"], round(gx, 2), round(gy, 2)))
    return errs


def main():
    g = load(os.path.join(AUTH, "geom_real.json"))
    meta = build_led_meta()
    nm = led_name_map()
    boards = load(os.path.join(AUTH, "B04R_build.json"))["boards"]
    # 板1 保留已验收的 IC 坐标，只重排 LED/背件
    old1 = load(os.path.join(AUTH, "B04R_CONV1_pcb_b1.json"))
    for bno, bd in enumerate(boards, 1):
        mode = "double" if bno in (2, 8) else "single"
        plan, err = plan_board(bno, bd, g, meta, nm, mode)
        if err:
            print("board%d FAIL %s" % (bno, err))
            continue
        if bno == 1:
            # 首板 IC 与背面 x 位置已验收，保留；只把 y 跟到新的 LED 分组
            ic = [p for p in old1["parts"] if p["kind"] == "IC"]
            oldback = [p for p in old1["parts"] if p["kind"] == "BACK"]
            newled = {p["ref"]: p for p in plan["parts"] if p["kind"] == "LED"}
            anchor = {it["ref"]: it.get("anchor_led") for it in bd["back"]}
            for p in oldback:
                a = anchor.get(p["ref"])
                if a and a in newled:
                    p = dict(p)
                    p["y"] = newled[a]["y"]
            # 重建：新 LED + 旧背件（y 已更新）+ 旧 IC + J1
            keep = [p for p in plan["parts"] if p["kind"] == "LED"]
            for p in oldback:
                a = anchor.get(p["ref"])
                if a and a in newled:
                    p["y"] = newled[a]["y"]
            plan["parts"] = keep + oldback + ic + [p for p in plan["parts"] if p["kind"] == "CONN"]
        errs = check(plan)
        print("board%d %s parts=%d errs=%d %s" % (bno, mode, len(plan["parts"]), len(errs), errs[:3]))
        if not errs:
            json.dump(plan, open(os.path.join(AUTH, "B04R_CONV1_pcb_b%d.json" % bno), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
