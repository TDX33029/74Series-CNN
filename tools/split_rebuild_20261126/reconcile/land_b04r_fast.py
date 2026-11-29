#!/usr/bin/env python3
"""B04R 单板快速落地：板框/六层/导入/J1 建网/批量摆件/保存复核。

用法：python land_b04r_fast.py --board 4 --window <live>
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
AUTH = os.path.join(os.path.dirname(HERE), ".work", "auth")
CLI = ["easyeda"]
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
PROJ = "f915e75a7ef6476a9362d994bfcd2727"


def jload(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception:
        return None


def run(*args, timeout=300):
    r = subprocess.run(CLI + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--window", required=True)
    a = ap.parse_args()
    b = a.board
    proj = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    rec = proj["B04R_CONV1"]["boards"]["B04R_CONV1-%d" % b]
    pcb = rec["p"]
    plan = json.load(open(os.path.join(AUTH, "B04R_CONV1_pcb_b%d.json" % b), encoding="utf-8"))
    n_exp = len(plan["parts"])
    print("board %d pcb %s expect %d" % (b, pcb, n_exp), flush=True)

    def step(name, *args, **kw):
        rc, out = run(*args, **kw)
        if rc != 0:
            print("  %s rc=%d %s" % (name, rc, out[:300]), flush=True)
        return rc, out

    # 1. 打开 PCB
    rc, out = step("open", "doc", "open", pcb, "--project", PROJ, "--window", a.window)
    if rc != 0:
        return 1

    # 2. 板框 + 六层
    step("outline", "pcb", "outline-set", "--doc", pcb, "--project", PROJ,
         "--points", "[[0,0],[3937.008,0],[3937.008,3228.346],[0,3228.346]]")
    step("stackup", "pcb", "stackup", "set", "--doc", pcb, "--project", PROJ,
         "--layers", "6", "--signal", "15,16,17,18")

    # 3. 导入器件
    rc, out = step("import1", "pcb", "import-changes", "--doc", pcb, "--project", PROJ)
    d = jload(out) or {}
    r = d.get("result") or {}
    print("  import1 rc=%s after=%s before=%s head=%r" % (rc, r.get("componentsAfter"), r.get("componentsBefore"), out[:200]), flush=True)

    # 4. 删除无网 J1，再导入一次让 J1 从原理图带网重建
    rc, out = step("list1", "pcb", "list", "--doc", pcb, "--project", PROJ, "--include-bbox")
    d = jload(out) or {}
    comps = (d.get("result") or d).get("components") or []
    j = next((c for c in comps if c.get("designator") == "J1"), None)
    if not j:
        print("  no J1 after import1 head=%r" % out[:300])
        return 3
    step("delJ1", "pcb", "delete", "--doc", pcb, "--project", PROJ, "--ids", j["primitiveId"])
    rc, out = step("import2", "pcb", "import-changes", "--doc", pcb, "--project", PROJ)
    d = jload(out) or {}
    r = d.get("result") or {}
    print("  import2 after=%s before=%s" % (r.get("componentsAfter"), r.get("componentsBefore")), flush=True)

    # 5. 读列表（含 J1 新 id）落盘，供批量摆件脚本使用
    rc, out = step("list2", "pcb", "list", "--doc", pcb, "--project", PROJ, "--include-bbox")
    with open(os.path.join(AUTH, "b%d_pcb_list_now.json" % b), "w", encoding="utf-8") as f:
        f.write(out)
    d = jload(out) or {}
    comps = (d.get("result") or d).get("components") or []
    if len(comps) != n_exp:
        print("  count mismatch got=%d expect=%d" % (len(comps), n_exp))
        return 4

    # 6. 批量摆件
    env2 = dict(ENV, EDA_WINDOW_ID=a.window, EDA_PROJ_UUID=PROJ, EDA_PROJ_NAME="74CNN-BRD-1129")
    r = subprocess.run([sys.executable, "-u", os.path.join(HERE, "place_b04r_bulk.py"),
                        "--board", str(b)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env2, timeout=3600)
    print("  place rc=%d %s" % (r.returncode, (r.stdout or "").strip().replace("\n", " | ")[:300]), flush=True)
    if r.returncode != 0:
        print(r.stderr[-800:])
        return 5

    # 7. 保存 + reload，再复核
    step("save", "pcb", "save", "--doc", pcb, "--project", PROJ)
    step("reload", "doc", "reload", pcb, "--project", PROJ)
    rc, out = step("list3", "pcb", "list", "--doc", pcb, "--project", PROJ, "--include-bbox")
    with open(os.path.join(AUTH, "b%d_pcb_list_after.json" % b), "w", encoding="utf-8") as f:
        f.write(out)
    rc, out = step("dump", "pcb", "dump", "--doc", pcb, "--project", PROJ)
    with open(os.path.join(AUTH, "b%d_dump.json" % b), "w", encoding="utf-8") as f:
        f.write(out)

    d = jload(out) or {}
    print("  dump copper=%s partial=%s comps=%s" % (d.get("copperLayers"), d.get("partial"),
                                                     len(d.get("components") or [])), flush=True)
    print("DONE board %d" % b, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
