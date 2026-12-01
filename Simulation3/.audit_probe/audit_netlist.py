# -*- coding: utf-8 -*-
"""任务一 第②层（Protel2 网表）+ 第④层（物理脚号）离线审计。
不引用 connectivity/SEAMS.csv 任何结论，全部从 .net 重新算。
输出：net_seams.json（40 道接缝逐脚）、net_headers.json（17 个 64p 排针）、net_power.json（电源审计）
"""
import os, sys, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
S3 = os.path.dirname(HERE)
sys.path.insert(0, S3)
from merge_export import parse_protel2, netlist_path

RAILS = {"GND", "+5V", "+VLED"}
GROUPS = [
    ("B04", "B04R_CONV1", ["B04R_CONV1-%d" % i for i in range(1, 12)]),
    ("B05", "B05A_POOL1", ["B05A-%d_POOL1" % i for i in range(1, 5)]),
    ("B06", "B06A_CONV2", ["B06A-%d_CONV2" % i for i in range(1, 11)]),
    ("B07", "B07A_POOL2", ["B07A-%d_POOL2" % i for i in range(1, 5)]),
    ("B08", "B08A_FC1", ["B08A-%d_FC1" % i for i in range(1, 13)]),
    ("B09", "B09A_FC2", ["B09A-%d_FC2" % i for i in range(1, 13)]),
    ("B10", "B10A_ARGMAX", ["B10A-%d_ARGMAX" % i for i in range(1, 5)]),
]

def load(mod, board):
    """-> (comps dict, pin_map {(ref,pin):net}, nets dict)"""
    p = netlist_path(mod, board)
    comps, nets = parse_protel2(p)
    pin_map = {}
    for net, pins in nets.items():
        for r, pin in pins:
            pin_map[(r, str(pin))] = net
    return comps, pin_map, nets, p

def connector_pins(pin_map, ref):
    return {pin: net for (r, pin), net in pin_map.items() if r == ref}

def is_signal(net):
    if net is None: return False
    if net in RAILS: return False
    u = net.upper()
    if u.startswith("SPARE"): return False
    return True

def main():
    seams, headers, power, boardinfo = [], [], [], []
    for mod, group, boards in GROUPS:
        for idx, bname in enumerate(boards, 1):
            comps, pin_map, nets, path = load(mod, bname)
            conns = {}
            for ref in ("J1", "J2", "J3", "J4", "J20401", "J20501", "J20601",
                        "J20701", "J20801", "J20901", "J21001", "J21101"):
                cp = connector_pins(pin_map, ref)
                if cp:
                    conns[ref] = cp
            # 64p 排针：设计号 J2xxxx 或 B04R 的 J1
            hdr = None
            for ref, cp in conns.items():
                if len(cp) == 64:
                    hdr = ref; break
            if mod == "B04":
                hdr = "J1" if "J1" in conns else hdr
            entry = dict(module=mod, group=group, board=bname, index=idx,
                         file=os.path.basename(path), parts=len(comps), nets=len(nets),
                         conns={r: dict(pins=len(cp),
                                        sig=sum(1 for v in cp.values() if is_signal(v)),
                                        rails=sorted({v for v in cp.values() if v in RAILS}))
                                for r, cp in conns.items()},
                         header=hdr)
            boardinfo.append(entry)
            if hdr:
                cp = conns[hdr]
                rows = []
                for pin in range(1, 65):
                    n = cp.get(str(pin))
                    kind = "empty" if not n else ("power" if n in RAILS else ("spare" if n.upper().startswith("SPARE") else "signal"))
                    rows.append(dict(module=mod, board=bname, header=hdr, pin=pin, net=n or "", kind=kind))
                headers.append(dict(module=mod, group=group, board=bname, header=hdr,
                                    pins=len(cp), nets=len({v for v in cp.values() if v}),
                                    power=sum(1 for r in rows if r["kind"] == "power"),
                                    signal=sum(1 for r in rows if r["kind"] == "signal"),
                                    spare=sum(1 for r in rows if r["kind"] == "spare"),
                                    rows=rows))
            # 电源审计：板上有无 GND/+5V/+VLED 网，连接器上有几个脚
            rails_on_board = {r: sum(1 for n in nets if n == r) for r in RAILS}
            power.append(dict(module=mod, board=bname, has_GND="GND" in nets, has_5V="+5V" in nets,
                              has_VLED="+VLED" in nets,
                              header_power_pins=sum(1 for n in conns.get(hdr, {}).values() if n in RAILS) if hdr else 0))

    # 40 道接缝：上板 J3 <-> 下板 J1
    for mod, group, boards in GROUPS:
        if mod == "B04":
            continue  # B04R 是 11 张单板，无 J3->J1
        for idx in range(len(boards) - 1):
            up, lo = boards[idx], boards[idx + 1]
            _, pm_u, _, _ = load(mod, up)
            _, pm_l, _, _ = load(mod, lo)
            cu = connector_pins(pm_u, "J3")
            cl = connector_pins(pm_l, "J1")
            rows = []
            for pin in range(1, 61):
                a, b = cu.get(str(pin)), cl.get(str(pin))
                if a is None or b is None:
                    verdict = "MISSING"
                elif a == b:
                    verdict = "SAME"
                else:
                    suf_a = a.rstrip("/").split("/")[-1].upper()
                    suf_b = b.rstrip("/").split("/")[-1].upper()
                    verdict = "LABEL_ALIAS" if suf_a == suf_b else "NET_MISMATCH"
                rows.append(dict(pin=pin, upper=a or "", lower=b or "", verdict=verdict))
            j24 = {}
            for ref in ("J2", "J4"):
                cp = connector_pins(pm_u, ref)
                j24[ref] = dict(pins=len(cp),
                                signal_pins=sorted(int(p) for p, n in cp.items() if is_signal(n)),
                                rails=sorted({v for v in cp.values() if v in RAILS}))
            cnt = collections.Counter(r["verdict"] for r in rows)
            seams.append(dict(module=mod, group=group, upper=up, lower=lo,
                              upper_conn="J3", lower_conn="J1",
                              same=cnt["SAME"], alias=cnt["LABEL_ALIAS"],
                              mismatch=cnt["NET_MISMATCH"], missing=cnt["MISSING"],
                              j2=j24["J2"], j4=j24["J4"], rows=rows))

    out = dict(seams=seams, headers=headers, power=power, boards=boardinfo)
    with open(os.path.join(HERE, "net_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("== 40 seams ==")
    print("%-4s %-16s %-16s %5s %6s %6s %7s  J2sig J4sig" % ("mod","upper","lower","SAME","ALIAS","MISM","MISS"))
    for s in seams:
        print("%-4s %-16s %-16s %5d %6d %6d %7d  %5d %5d" % (
            s["module"], s["upper"], s["lower"], s["same"], s["alias"], s["mismatch"], s["missing"],
            len(s["j2"]["signal_pins"]), len(s["j4"]["signal_pins"])))
    print("\n== headers ==")
    for h in headers:
        print("%-4s %-16s %-8s pins=%2d nets=%3d pow=%2d sig=%2d spare=%2d" % (
            h["module"], h["board"], h["header"], h["pins"], h["nets"], h["power"], h["signal"], h["spare"]))
    print("\n== power ==")
    for p in power:
        print("%-4s %-16s GND=%s 5V=%s VLED=%s hdrPower=%d" % (
            p["module"], p["board"], p["has_GND"], p["has_5V"], p["has_VLED"], p["header_power_pins"]))

main()
