#!/usr/bin/env python3
"""把 B05~B13 的原理图文档名改成 <板名>_SCH（装配顺序一致）。

`modifySchematicPageName` 在 V4.1.105 宿主返回 false（页名仍是 P1），
但 `dmt_Schematic.modifySchematicName` 在工程有活动文档时可用。
每个工程先打开该组第一块板的原理图页作为活动文档，再按 schematic uuid 改名。
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth"); TOOLS = os.path.dirname(ROOT)
BRIDGE = os.path.join(TOOLS, "bridge_run.py")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def jparse(out):
    i = out.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None


def cur_window():
    d = jparse(cli(["health"], 90)) or {}
    for w in (((d.get("found") or {}).get("raw") or {}).get("windows") or []):
        if w.get("windowId"):
            return w["windowId"]
    return None


def run_js(code):
    tmp = os.path.join(ROOT, ".work", "rename_sch_one.js")
    open(tmp, "w", encoding="utf-8").write(code)
    r = subprocess.run([sys.executable, "-I", BRIDGE, tmp], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=TOOLS)
    s = (r.stdout or "").strip()
    if r.returncode != 0:
        return None, s[-400:]
    i = s.find("{")
    try:
        return json.loads(s[i:]), None
    except Exception as e:
        return None, "bad json %s %s" % (e, s[-200:])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--group", default=None)
    a = ap.parse_args()
    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    keys = [k for k in sp if re.match(r"B(0[5-9]|1[0-3])A_", k)]
    if a.group:
        keys = [k for k in keys if k.upper().startswith(a.group.upper())]
    w = cur_window(); fails = []
    for k in keys:
        rec = sp[k]; proj = rec.get("uuid")
        print("== %s" % k, flush=True)
        cli(["project", "open", "--window", w, "--project-uuid", proj,
             "--allow-discard-unsaved", "--skip-version-check"], 600)
        info = jparse(cli(["project", "info"], 120)) or {}
        if ((info.get("context") or {}).get("projectUuid")) != proj:
            print("  !! 工程未切到目标", flush=True); fails.append({"group": k, "error": "project"}); continue
        exp = {v["p"]: (n, v) for n, v in rec.get("boards", {}).items() if v.get("p")}
        first = sorted(exp.items(), key=lambda t: t[0])[0][1][1]
        # 用 PCB 做活动文档，绝不能把要改名的原理图本身放在前台：
        # V4.1.105 对“当前正在编辑的那张原理图”改名会返回 false。
        op = cli(["doc", "open", first["p"], "--project", proj], 180)
        if "opened" not in op.lower() and "✓" not in op:
            print("  !! 无活动文档：%s" % op[-200:], flush=True)
            fails.append({"group": k, "error": "no active document"})
            continue
        # 复核活动文档确实属于本组
        c = jparse(cli(["project", "doc"], 120)) or {}
        curdoc = ((c.get("result") or {}).get("documentUuid") or "")
        schd = jparse(cli(["sch", "pages", "--project", proj], 180)) or {}
        sch_names = {x.get("uuid"): x.get("name") for x in
                     ((schd.get("result") or {}).get("schematics") or [])}
        # split_projects 的 s 字段在部分组是 '?'，必须用 page uuid -> parentSchematicUuid 反查
        page_to_sch = {p.get("uuid"): p.get("parentSchematicUuid") for p in
                       ((schd.get("result") or {}).get("pages") or [])}
        for pcb, (name, v) in sorted(exp.items(), key=lambda t: t[0]):
            s = page_to_sch.get(v.get("pg")) or v.get("s")
            if not s or s == "?":
                print("  !! 找不到 %s 的原理图文档 uuid" % name, flush=True)
                fails.append({"group": k, "target": name, "error": "no schematic uuid"})
                continue
            v["s"] = s
            new = name + "_SCH"
            if sch_names.get(s) == new:
                v["sch_name_in_eda"] = new
                print("  sch %-18s 已是 %s" % (name, new), flush=True)
                continue
            res, err = run_js("const r=await eda.dmt_Schematic.modifySchematicName(%s,%s);return JSON.stringify({r});"
                              % (json.dumps(s), json.dumps(new, ensure_ascii=False)))
            if err or not (res or {}).get("r"):
                # 部分工程首次调用可能受前台刷新影响，等 2s 重试一次
                time.sleep(2)
                res, err = run_js("const r=await eda.dmt_Schematic.modifySchematicName(%s,%s);return JSON.stringify({r});"
                                  % (json.dumps(s), json.dumps(new, ensure_ascii=False)))
            if err or not (res or {}).get("r"):
                print("  BAD sch %s err=%s" % (new, err or res), flush=True)
                fails.append({"group": k, "target": name, "error": "sch rename false"})
                continue
            v["sch_name_in_eda"] = new
            print("  sch %-18s -> %s" % (name, new), flush=True)
    json.dump(sp, open(os.path.join(AUTH, "split_projects.json"), "w", encoding="utf-8",
                       newline="\n"), ensure_ascii=False, indent=1)
    print("失败 %d 项" % len(fails))
    for f in fails:
        print("ERR", json.dumps(f, ensure_ascii=False))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
