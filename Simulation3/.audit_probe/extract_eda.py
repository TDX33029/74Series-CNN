# -*- coding: utf-8 -*-
"""任务一 第①③层抽取：原理图 connectivity IR（标签文本）+ PCB dump（PAD_NET）。

只读。串行独占 EDA 窗口 f57fad02（自动化专用，不是用户的 BM1746N1）。

用法:
  python extract_eda.py --groups B05,B06          # 只跑指定组
  python extract_eda.py --all                      # 全部 7 组（57 板）
  python extract_eda.py --resume                   # 跳过已存在且校验通过的文件
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
S3 = os.path.dirname(HERE)
# 两个命名空间不同：connector(60832) 与官方桥(49620) 各自的 windowId 不能混用。
CONNECTOR_WINDOW = "f57fad02-58df-4ae6-b2ed-a64a807b07b2"  # 自动化窗口，easyeda CLI 用
BRIDGE = "http://127.0.0.1:49620/execute"


def bridge_window_id():
    """官方桥只暴露它自己命名空间里的 windowId；必须恰好 1 个且不是用户窗口。"""
    try:
        d = json.loads(urllib.request.urlopen("http://127.0.0.1:49620/eda-windows",
                                              timeout=10).read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    wins = [w for w in (d.get("windows") or []) if w.get("connected")]
    if len(wins) != 1:
        return None
    return wins[0]["windowId"]

# group key -> (project uuid, board name predicate)
GROUPS = {
    # B04R 11 块板不在独立工程里，而在 74CNN-BRD-1129 主工程（split_projects.json 的 B04A_CONV1 uuid 已失效）
    "B04": ("f915e75a7ef6476a9362d994bfcd2727", lambda n: n.startswith("B04R_CONV1-")),
    "B05": ("2a6c04d9a5634c1a9af943051daac1b3", lambda n: n.startswith("B05A-")),
    "B06": ("e454e80a3103434389e53635d4a89db0", lambda n: n.startswith("B06A-")),
    "B07": ("78a055e2e4a14292a593ca57aec5a066", lambda n: n.startswith("B07A-")),
    "B08": ("197637d5cdfa4d5cbfd230d61ead03b7", lambda n: n.startswith("B08A-")),
    "B09": ("dd45b3642e5d47e3ac763f4cfff3b711", lambda n: n.startswith("B09A-")),
    "B10": ("5e8116b7091c4a7cbbeb685238d0ff3b", lambda n: n.startswith("B10A-")),
}
ORDER = ["B05", "B06", "B07", "B08", "B09", "B10", "B04"]


def bridge(code, timeout=180):
    body = json.dumps({"windowId": bridge_window_id(), "code": code}).encode("utf-8")
    req = urllib.request.Request(BRIDGE, data=body, headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "error": str(exc)}


def cli(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    p = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def open_project(uuid, tries=8):
    """切工程并校验前台 uuid。切工程后宿主有一段时间返回 null，必须重试确认。"""
    rc, out = cli(["project", "open", "--project-uuid", uuid,
                   "--allow-discard-unsaved", "--window", CONNECTOR_WINDOW], timeout=600)
    if rc != 0:
        return False, out[-600:]
    got, name = None, None
    for _ in range(tries):
        r = bridge("const p=await eda.dmt_Project.getCurrentProjectInfo(); return {u:p&&p.uuid,n:p&&p.friendlyName};")
        res = r.get("result") or {}
        got, name = res.get("u"), res.get("n")
        if got == uuid:
            return True, name
        time.sleep(2.0)
    return False, "project focus mismatch: want %s got %s" % (uuid, got)


def list_boards(pred):
    r = bridge("const b=await eda.dmt_Board.getAllBoardsInfo();"
               "return (b||[]).map(x=>({n:x.name,"
               "pages:(x.schematic&&x.schematic.page||[]).map(p=>p.uuid),"
               "pcb:x.pcb&&x.pcb.uuid, pcbName:x.pcb&&x.pcb.name}));")
    if not r.get("success"):
        return None, json.dumps(r, ensure_ascii=False)[:400]
    boards = [b for b in (r.get("result") or []) if pred(b.get("n") or "")]
    boards.sort(key=lambda b: int("".join(ch for ch in b["n"].split("-")[1] if ch.isdigit())))
    return boards, None


def validate(path, kind):
    """返回 (ok, detail)"""
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return False, "json error: %s" % exc
    if kind == "conn":
        n = len(d.get("components") or [])
        return (n > 0), "components=%d nets=%d issues=%d" % (
            n, len(d.get("nets") or []), len(d.get("issues") or []))
    n = len(d.get("components") or [])
    return (n > 0), "components=%d copperLayers=%s outline=%s" % (
        n, d.get("copperLayers"), "yes" if d.get("outline") else "NO")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--only-board", default="")
    args = ap.parse_args()

    keys = ORDER if args.all else [g.strip() for g in args.groups.split(",") if g.strip()]
    if not keys:
        raise SystemExit("pass --all or --groups B05,B06")

    log_path = os.path.join(HERE, "EXTRACT_LOG.json")
    log = json.load(open(log_path, encoding="utf-8")) if os.path.exists(log_path) else {}
    log.setdefault("connectorWindowId", CONNECTOR_WINDOW)
    log.setdefault("bridgeWindowId", bridge_window_id())
    log.setdefault("groups", {})

    for gk in keys:
        uuid, pred = GROUPS[gk]
        ok, info = open_project(uuid)
        print("[%s] open %s -> %s %s" % (gk, uuid, ok, info))
        if not ok:
            log["groups"].setdefault(gk, {})["open_error"] = info
            json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            continue

        boards, err = list_boards(pred)
        if boards is None:
            log["groups"].setdefault(gk, {})["list_error"] = err
            json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            continue
        print("[%s] %d boards" % (gk, len(boards)))
        glog = log["groups"].setdefault(gk, {})
        glog["project_uuid"] = uuid
        glog["project_name"] = info
        glog["boards"] = glog.get("boards") or {}

        for b in boards:
            name = b["n"]
            if args.only_board and name != args.only_board:
                continue
            cp = os.path.join(HERE, "conn_%s.json" % name)
            pp = os.path.join(HERE, "pcb_%s.json" % name)
            rec = glog["boards"].setdefault(name, {})
            rec.update(pcb_name=b.get("pcbName"), pcb_uuid=b.get("pcb"),
                       pages=b.get("pages") or [])

            # 1) schematic connectivity
            if args.resume and os.path.exists(cp) and validate(cp, "conn")[0]:
                rec["conn"] = "cached"
            else:
                page = (b.get("pages") or [None])[0]
                if not page:
                    rec["conn_error"] = "no schematic page"
                else:
                    rc, out = cli(["sch", "connectivity", "--page", page, "--window", CONNECTOR_WINDOW])
                    if rc != 0:
                        rec["conn_error"] = out[-400:]
                    else:
                        start = out.find("{")
                        if start < 0:
                            rec["conn_error"] = "no json in output: " + out[-300:]
                        else:
                            try:
                                obj = json.loads(out[start:])
                                json.dump(obj, open(cp, "w", encoding="utf-8"),
                                          ensure_ascii=False, indent=1)
                                okv, det = validate(cp, "conn")
                                rec["conn"] = ("ok " + det) if okv else ("INVALID " + det)
                            except Exception as exc:  # noqa: BLE001
                                rec["conn_error"] = "parse: %s" % exc
                    rec["page_uuid"] = page

            # 2) pcb dump
            if args.resume and os.path.exists(pp) and validate(pp, "pcb")[0]:
                rec["pcb"] = "cached"
            else:
                pu = b.get("pcb")
                if not pu:
                    rec["pcb_error"] = "no pcb uuid"
                else:
                    rc, out = cli(["pcb", "dump", "--window", CONNECTOR_WINDOW, "--doc", pu,
                                   "--no-silk", "--no-rules", "--no-layers", "--out", pp],
                                  timeout=420)
                    if rc != 0 or not os.path.exists(pp):
                        rec["pcb_error"] = out[-400:]
                    else:
                        okv, det = validate(pp, "pcb")
                        rec["pcb"] = ("ok " + det) if okv else ("INVALID " + det)
            rec["done_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("  %-20s conn=%-40s pcb=%s" % (name, (rec.get("conn") or rec.get("conn_error") or "")[:40],
                                                (rec.get("pcb") or rec.get("pcb_error") or "")[:60]))

    # summary
    tot = ok = 0
    for gk, g in log.get("groups", {}).items():
        for name, rec in (g.get("boards") or {}).items():
            tot += 1
            if str(rec.get("conn", "")).startswith(("ok", "cached")) and \
               str(rec.get("pcb", "")).startswith(("ok", "cached")):
                ok += 1
    print("\nSUMMARY %d/%d boards complete -> %s" % (ok, tot, log_path))


if __name__ == "__main__":
    main()
