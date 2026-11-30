#!/usr/bin/env python3
"""把各组端板的 30p×2 连接器改到最终机械拓扑（现场 EDA 版）。

- 中间板不动（4 个：上 J1/J2、下 J3/J4）。
- 顶端板 b1：只留背面 J3(下 y=235.3465) + J4(上 y=3052.762)，删除 J1/J2。
- 底端板 bN：只留正面 J1(上 y=2993) + J2(下 y=175.5845)，删除 J3/J4。
- 坐标是 bbox 中心（easyeda pcb modify --center 的语义）。
- 每板 save/reload 后回读连接器数量、层与 y；不碰布线。

用法：
    python -I -u reconcile/fix_conn_topology_eda.py --group B08
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
WIN = "5802eaed-ce50-4753-8947-0ae313a1afa6"
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TOP_J3_Y = 235.3464534
TOP_J4_Y = 3052.762
BOT_J1_Y = 2993.0
BOT_J2_Y = 175.5845


def cli(args, timeout=300):
    r = subprocess.run(["easyeda"] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def parse_json(s):
    if not s:
        return None
    i = s.find("{")
    if i < 0:
        return None
    try:
        return json.loads(s[i:])
    except Exception:
        return None


def pcb_list(doc):
    rc, out, err = cli(["pcb", "list", "--doc", doc, "--include-bbox"])
    if rc != 0:
        raise RuntimeError("pcb list failed: %s %s" % (out, err))
    d = parse_json(out)
    return (d or {}).get("result", {}).get("components") or []


def by_ref(comps):
    return {c.get("designator"): c for c in comps}


def delete(doc, refs):
    ids = [r["primitiveId"] for r in refs if r and r.get("primitiveId")]
    if not ids:
        return
    rc, out, err = cli(["pcb", "delete", "--doc", doc, "--ids", ",".join(ids)])
    print("  delete %s: rc=%d %s" % ([r["designator"] for r in refs], rc,
                                     (out or err)[:120]))


def set_layer(doc, ref, layer):
    if not ref or int(ref.get("layer") or 1) == layer:
        return
    rc, out, err = cli(["pcb", "modify", "--doc", doc, "--id",
                        ref["primitiveId"], "--patch",
                        json.dumps({"layer": layer})])
    print("  %s -> layer%d: rc=%d %s" % (ref["designator"], layer, rc,
                                         (out or err)[:120]))


def set_center(doc, ref, y):
    if not ref:
        return
    cur = ((ref.get("bbox") or {}).get("minY", 0) +
           (ref.get("bbox") or {}).get("maxY", 0)) / 2.0
    if abs(cur - y) <= 0.5:
        return
    rc, out, err = cli(["pcb", "modify", "--doc", doc, "--id",
                        ref["primitiveId"], "--center", "--x", "1968",
                        "--y", str(y)])
    print("  %s center y=%.3f: rc=%d %s" % (ref["designator"], y, rc,
                                            (out or err)[:120]))


def fix_board(project, doc, top_end):
    comps = pcb_list(doc)
    d = by_ref(comps)
    print("板 %s 当前 %d 件，J=%s" % (doc, len(comps),
          [(k, d[k].get("layer"), round(((d[k].get("bbox") or {}).get("minY", 0) +
            (d[k].get("bbox") or {}).get("maxY", 0)) / 2.0, 1))
           for k in ("J1", "J2", "J3", "J4") if k in d]))
    if top_end:
        deleted = [d.get("J1"), d.get("J2")]
        delete(doc, deleted)
        deleted_n = sum(1 for x in deleted if x)
        j3, j4 = d.get("J3"), d.get("J4")
        if not j3 or not j4:
            raise RuntimeError("顶端板缺 J3/J4")
        set_layer(doc, j3, 2)
        j3 = dict(j3, layer=2)
        set_center(doc, j3, TOP_J3_Y)
        set_center(doc, j4, TOP_J4_Y)
        expect = ("J3", "J4")
    else:
        deleted = [d.get("J3"), d.get("J4")]
        delete(doc, deleted)
        deleted_n = sum(1 for x in deleted if x)
        j1, j2 = d.get("J1"), d.get("J2")
        if not j1 or not j2:
            raise RuntimeError("底端板缺 J1/J2")
        set_center(doc, j1, BOT_J1_Y)
        set_layer(doc, j2, 1)
        j2 = dict(j2, layer=1)
        set_center(doc, j2, BOT_J2_Y)
        expect = ("J1", "J2")
    rc, out, err = cli(["doc", "reload", "--doc", doc], timeout=600)
    print("  reload rc=%d %s" % (rc, (out or err)[:120]))
    comps2 = pcb_list(doc)
    d2 = by_ref(comps2)
    got = tuple(sorted(k for k in d2 if k in ("J1", "J2", "J3", "J4")))
    ys = []
    for k in expect:
        c = d2.get(k)
        if not c:
            ys.append((k, None, None))
            continue
        y = ((c.get("bbox") or {}).get("minY", 0) +
             (c.get("bbox") or {}).get("maxY", 0)) / 2.0
        ys.append((k, c.get("layer"), round(y, 3)))
    print("  回读 %d 件，conns=%s %s" % (len(comps2), got, ys))
    return got == expect and len(comps2) == len(comps) - deleted_n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    a = ap.parse_args()
    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    gname = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not gname:
        raise SystemExit("group not found")
    rec = sp[gname]
    uuid = rec["uuid"]
    boards = rec["boards"]
    nums = sorted(int(re.search(r"-(\d+)_", k).group(1)) for k in boards)
    if len(nums) == 1:
        print("单板组，跳过端板修正")
        return
    rc, out, err = cli(["project", "open", "--window", WIN,
                        "--project-uuid", uuid, "--allow-discard-unsaved",
                        "--skip-version-check"], timeout=600)
    if rc != 0:
        raise RuntimeError("project open failed: %s %s" % (out, err))
    bynum = {int(re.search(r"-(\d+)_", k).group(1)): v for k, v in boards.items()}
    ok = True
    for n, is_top in ((nums[0], True), (nums[-1], False)):
        print("=== %s 板%d %s端 ===" % (gname, n, "顶" if is_top else "底"))
        ok = fix_board(uuid, bynum[n]["p"], is_top) and ok
    print("RESULT", gname, "OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
