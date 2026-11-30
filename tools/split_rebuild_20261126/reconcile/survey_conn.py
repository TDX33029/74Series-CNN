# -*- coding: utf-8 -*-
"""回读 B05~B13 全部板的器件数/连接器拓扑，与源布局比对，只做统计不改任何东西。"""
import json, os, re, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(*args, timeout=120):
    p = subprocess.run(["easyeda", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    out = p.stdout.strip()
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"{args[0]} rc={p.returncode} {out[:200]} {p.stderr[:200]}")
    return json.loads(out[i:])


def window_id():
    h = cli("health")
    return h["found"]["raw"]["windows"][0]["windowId"]


def main():
    w = window_id()
    print(f"window {w}", flush=True)
    groups = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    rows = []
    for gname in [f"B{i:02d}A_{n}" for i, n in [(5, "POOL1"), (6, "CONV2"), (7, "POOL2"),
                  (8, "FC1"), (9, "FC2"), (10, "ARGMAX"), (11, "BUSFAB"), (12, "HOSTIO"), (13, "LUT")]]:
        g = groups.get(gname)
        if not g:
            print(f"!! 无工程 {gname}", flush=True); continue
        print(f"\n=== {gname} ===", flush=True)
        cli("project", "open", "--window", w, "--project-uuid", g["uuid"],
            "--allow-discard-unsaved", "--skip-version-check", timeout=180)
        for bname, b in g["boards"].items():
            m = re.search(r"-(\d+)_", bname)
            idx = int(m.group(1)) if m else 1
            srcp = os.path.join(AUTH, f"{gname}_pcb_b{idx}.json")
            src = json.load(open(srcp, encoding="utf-8"))
            exp = len(src["parts"]) + len(src["conns"])
            try:
                r = cli("pcb", "list", "--window", w, "--doc", b["p"], "--include-bbox")["result"]
                comps = r["components"]
                js = [(c["designator"], c["layer"], round(c["center"]["y"], 2))
                      for c in comps if c["designator"] in ("J1", "J2", "J3", "J4")]
                got = len(comps)
                okc = [(j[0], j[1], j[2]) for j in sorted(js)]
                want = [(k, v[2], round(v[1], 2)) for k, v in src["conns"].items()]
                cok = okc == sorted(want)
                rows.append((gname, bname, got, exp, got - exp, ",".join(x[0] for x in sorted(js)), cok))
                print(f"  {bname:18s} EDA={got:4d} 期望={exp:4d} 差={got-exp:+4d} "
                      f"J={[x[0] for x in sorted(js)]} 拓扑{'OK' if cok else 'BAD'}", flush=True)
            except Exception as e:
                rows.append((gname, bname, -1, exp, 0, "ERR", False))
                print(f"  {bname} ERR {e}", flush=True)
    with open(os.path.join(ROOT, ".work", "conn_survey.csv"), "w", encoding="utf-8-sig", newline="") as f:
        import csv
        w = csv.writer(f); w.writerow(["group", "board", "eda", "expected", "diff", "J", "conn_ok"])
        w.writerows(rows)
    good = [r for r in rows if r[4] == 0 and r[6]]
    print(f"\n总结：{len(good)}/{len(rows)} 板「件数齐 + 连接器拓扑正确」", flush=True)


if __name__ == "__main__":
    main()
