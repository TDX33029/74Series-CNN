#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把中间板/单板的 4 个连接器统一到最终机械拓扑（不改数量）。"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix_conn_topology_eda as F

sys.stdout.reconfigure(encoding="utf-8")

TARGET = {
    "J1": (1, F.BOT_J1_Y),
    "J2": (2, F.TOP_J4_Y),
    "J3": (1, F.BOT_J2_Y),
    "J4": (2, F.TOP_J3_Y),
}


def fix_middle(doc):
    comps = F.pcb_list(doc)
    d = F.by_ref(comps)
    print("板 %s 当前 %d 件，J=%s" % (doc, len(comps),
          [(k, d[k].get("layer"), round(((d[k].get("bbox") or {}).get("minY", 0) +
            (d[k].get("bbox") or {}).get("maxY", 0)) / 2.0, 2))
           for k in TARGET if k in d]))
    for k, (layer, y) in TARGET.items():
        c = d.get(k)
        if not c:
            raise RuntimeError("缺 %s" % k)
        F.set_layer(doc, c, layer)
        F.set_center(doc, c, y)
    rc, out, err = F.cli(["doc", "reload", "--doc", doc], timeout=600)
    print("  reload rc=%d %s" % (rc, (out or err)[:120]))
    comps2 = F.pcb_list(doc)
    d2 = F.by_ref(comps2)
    got = [(k, d2[k].get("layer"), round(((d2[k].get("bbox") or {}).get("minY", 0) +
            (d2[k].get("bbox") or {}).get("maxY", 0)) / 2.0, 3))
           for k in sorted(TARGET) if k in d2]
    ok = len(got) == 4 and all(
        (k, int(l), round(y, 2)) == (k, TARGET[k][0], round(TARGET[k][1], 2))
        for k, l, y in got)
    print("  回读 %d 件，J=%s %s" % (len(comps2), got, "OK" if ok else "BAD"))
    return ok


def main():
    sp = json.load(open(os.path.join(F.AUTH, "split_projects.json"), encoding="utf-8"))
    targets = [("B06A_CONV2", "B06A-5_CONV2"), ("B09A_FC2", "B09A-10_FC2"),
               ("B13A_LUT", "B13A-1_LUT")]
    ok = True
    for gname, bname in targets:
        rec = sp[gname]
        rc, out, err = F.cli(["project", "open", "--window", F.WIN,
                              "--project-uuid", rec["uuid"],
                              "--allow-discard-unsaved", "--skip-version-check"], timeout=600)
        if rc != 0:
            raise RuntimeError("project open %s failed: %s %s" % (gname, out, err))
        print("=== %s %s ===" % (gname, bname))
        ok = fix_middle(rec["boards"][bname]["p"]) and ok
    print("RESULT", "OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
