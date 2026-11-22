#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Parameterized batch-routing orchestrator for the 74CNN-BRD B03 remaining boards.

Mirrors the flow validated on B03-1: fixed window + fixed doc, MSYS_NO_PATHCONV=1,
6 signal layers, 8-net batches, save->reload->DRC gate Clearance=0 after every batch,
per-net retry fallback, final save->reload->fresh dump->DRC.

Stages (resumable): init | stack | route | retry | final | all

Usage:
  python route_board.py init  --board B03-2_MEMORY [--window WIN]
  python route_board.py stack --board B03-2_MEMORY
  python route_board.py route --board B03-2_MEMORY [--start 0] [--end N] [--size 8]
  python route_board.py retry --board B03-2_MEMORY [--budgets 100,240]
  python route_board.py final --board B03-2_MEMORY
  python route_board.py all   --board B03-2_MEMORY
"""
import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = HERE  # set from --out-dir in main (B04 uses ../route_b04)
CONFIG_FILE = os.path.join(HERE, "_b03_remaining_boards.json")
POWER = ["GND", "+5V", "+VLED"]
POWER_SET = set(POWER)
LAYERS = "1,2,15,16,17,18"
PROJECT = "74CNN-BRD"
# Fixed window for the whole batch. Original 5f9bd39e/8c7aab56 were lost when the
# EDA host stalled during B03-2; two authorized eda_recover.py restarts produced
# 949cdf2d then this id. --window is always passed explicitly.
WIN_DEFAULT = "e66e2a9d-73bb-47ec-9969-52e82c54d784"
_env = os.environ.copy()
_env["MSYS_NO_PATHCONV"] = "1"


# ---------- helpers ----------
def cfg(board):
    all_cfg = json.load(open(CONFIG_FILE, encoding="utf-8"))
    if board not in all_cfg:
        raise SystemExit("unknown board %s (available: %s)" % (board, ", ".join(all_cfg)))
    c = dict(all_cfg[board])
    c["board"] = board
    return c


def p(name, board):
    return os.path.join(OUT_DIR, "%s_%s" % (board, name))


def run(cmd, timeout_s=None):
    try:
        pr = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=timeout_s, env=_env, shell=False)
        return pr.returncode, pr.stdout.decode("utf-8", "replace"), False
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return -999, out, True


def parse_json(text):
    start = 0
    while True:
        i = text.find("{", start)
        if i < 0:
            return None
        try:
            return json.JSONDecoder().raw_decode(text[i:])[0]
        except Exception:
            start = i + 1


def cmd_drc(c):
    return ["easyeda", "pcb", "drc", "--json", "--timeout", "120",
            "--window", c["window"], "--doc", c["doc"]]


def eda_alive():
    rc, out, to = run(["easyeda", "health"], timeout_s=60)
    d = parse_json(out)
    raw = (d or {}).get("found", {}).get("raw", {})
    return bool(raw.get("windows"))


def drc(c, save_raw=None):
    """Run DRC. A null/shape-broken result is NOT a clearance violation.

    Retry once after a doc reload when the host is still alive; if the window list
    is empty the EDA host has stalled -> raise so the caller can use eda_recover.py.
    """
    rc, out, to = run(cmd_drc(c), timeout_s=200)
    d = parse_json(out)
    if not isinstance(d, dict) or not isinstance(d.get("counts"), dict) or not d.get("violations"):
        if not eda_alive():
            raise SystemExit("EDA_STUCK: DRC unreadable and windows=[]; run eda_recover.py")
        # connector degradation under repeated DRC: pause + light read before one retry
        time.sleep(20)
        run(["easyeda", "pcb", "layers", "--window", c["window"], "--doc", c["doc"]], timeout_s=90)
        time.sleep(5)
        rc, out, to = run(cmd_drc(c), timeout_s=200)
        d = parse_json(out)
    if save_raw:
        open(save_raw, "w", encoding="utf-8").write(out)
    return d, out, to


def counts(d):
    return d.get("counts", {}) if isinstance(d, dict) else {}


def clr_of(d):
    c = counts(d)
    # DRC may omit the Clearance Error key entirely when zero (as in baseline)
    return c.get("Clearance Error", 0) if d else -1


def signal_unrouted(d):
    """Return Counter(net -> unconnected point count) for signal nets only."""
    if not d:
        return Counter()
    return Counter(v.get("net") for v in d.get("violations", [])
                   if v.get("rule") == "Connection Error"
                   and v.get("net") and v.get("net") not in POWER_SET)


def clearance_nets(d):
    if not d:
        return []
    s = set()
    for v in d.get("violations", []):
        if "clearance" in str(v.get("rule", "")).lower():
            if v.get("net") and v.get("net") not in POWER_SET:
                s.add(v["net"])
    return sorted(s)


def save_reload_drc(c, tag=""):
    run(["easyeda", "pcb", "save", "--window", c["window"], "--doc", c["doc"]], timeout_s=120)
    run(["easyeda", "doc", "reload", "--window", c["window"], "--doc", c["doc"]], timeout_s=180)
    d, out, to = drc(c)
    return d, to


def autoroute(c, nets, budget_s, tag=""):
    cmd = ["easyeda", "pcb", "autoroute", "--timeout", "%ds" % budget_s,
           "--optimize", "completion", "--layers", LAYERS]
    for n in nets:
        cmd += ["--net", n]
    for n in POWER:
        cmd += ["--ignore-net", n]
    cmd += ["--window", c["window"], "--doc", c["doc"]]
    rc, out, to = run(cmd, timeout_s=budget_s + 60)
    d = parse_json(out)
    res = d.get("result", {}) if isinstance(d, dict) else {}
    router = res.get("router", {}) if isinstance(res, dict) else {}
    if isinstance(router, dict) and "successNetsCount" in router:
        res = dict(res)
        res["successNetsCount"] = router.get("successNetsCount")
        res["failedNets"] = router.get("failedNets")
    return rc, to, res, out


def log(path, entry):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def open_board(c):
    # doc.open makes the target PCB foreground; --doc on every later command re-confirms it
    rc, out, to = run(["easyeda", "doc", "open", c["doc"], "--window", c["window"],
                       "--project", PROJECT], timeout_s=180)
    d = parse_json(out)
    ok = bool(d and d.get("ok"))
    if not ok:
        print("WARN doc.open rc=%s to=%s out=%s" % (rc, to, out[:400]), flush=True)
    return ok


# ---------- stage: init (baseline) ----------
def stage_init(c):
    b = c["board"]
    open_board(c)
    # fresh dump (with copper)
    out_path = p("before.json", b)
    rc, out, to = run(["easyeda", "pcb", "dump", "--include-copper", "--label", b,
                       "--out", out_path, "--window", c["window"], "--doc", c["doc"]],
                      timeout_s=180)
    open(p("before_dump.txt", b), "w", encoding="utf-8").write(out)
    if not os.path.exists(out_path):
        raise SystemExit("baseline dump failed: %s" % out[:500])
    snap = json.load(open(out_path, encoding="utf-8"))

    d, _, _ = drc(c, save_raw=p("baseline_drc.json", b))
    if not d:
        raise SystemExit("baseline DRC unreadable")
    ctr = Counter(v.get("net") for v in d.get("violations", [])
                  if v.get("rule") == "Connection Error" and v.get("net"))
    sig = {n: k for n, k in ctr.items() if n not in POWER_SET}
    pw = {n: k for n, k in ctr.items() if n in POWER_SET}
    json.dump({"signal_nets": sig, "power_nets": pw},
              open(p("baseline_nets.json", b), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, sort_keys=True)

    bb = snap.get("outline", {}).get("bbox", {})
    inside = 0
    outside = []
    for comp in snap.get("components", []):
        x, y = comp.get("x"), comp.get("y")
        if (x is not None and y is not None and bb and
                bb["minX"] <= x <= bb["maxX"] and bb["minY"] <= y <= bb["maxY"]):
            inside += 1
        else:
            outside.append(comp.get("designator"))
    cop = snap.get("copper", {})
    summary = {
        "board": b, "doc": c["doc"], "window": c["window"],
        "capturedAt": snap.get("capturedAt"),
        "capture_sha256": snap.get("semanticSha256"),
        "copperLayers": snap.get("copperLayers"),
        "components": len(snap.get("components", [])),
        "components_inside_outline": inside,
        "components_outside_outline": outside,
        "outline_bbox": bb,
        "silk": len(snap.get("silk", [])),
        "lines": len(cop.get("lines", [])), "vias": len(cop.get("vias", [])),
        "pours": len(cop.get("pours", [])), "poured": len(cop.get("poured", [])),
        "regions": len(cop.get("regions", [])), "fills": len(cop.get("fills", [])),
        "baseline_counts": counts(d),
        "baseline_clearance": clr_of(d),
        "signal_net_count": len(sig), "signal_unconnected_points": sum(sig.values()),
        "power_unconnected_points": sum(pw.values()),
        "expected_signal_nets": c.get("signal_nets"),
        "expected_baseline_signal_unconnected": c.get("baseline_signal_unconnected"),
        "partial": snap.get("partial"),
    }
    json.dump(summary, open(p("baseline_summary.json", b), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("INIT %s: layers=%s comps=%d inside=%d lines=%d vias=%d pours=%d "
          "signal_nets=%d signal_pts=%d clearance=%s" %
          (b, summary["copperLayers"], summary["components"], inside,
           summary["lines"], summary["vias"], summary["pours"],
           len(sig), sum(sig.values()), summary["baseline_clearance"]), flush=True)
    ok = (summary["copperLayers"] == 2 and summary["lines"] == 0 and summary["vias"] == 0
          and summary["pours"] == 0 and summary["components"] > 0 and not outside
          and summary["baseline_clearance"] == 0)
    print("INIT validation: %s" % ("PASS" if ok else "FAIL"), flush=True)
    if not ok:
        raise SystemExit(2)
    return summary


# ---------- stage: stack ----------
def stage_stack(c):
    b = c["board"]
    open_board(c)
    rc, out, to = run(["easyeda", "pcb", "stackup", "set", "--layers", "6",
                       "--window", c["window"], "--doc", c["doc"]], timeout_s=180)
    open(p("stackup6_set.txt", b), "w", encoding="utf-8").write(out)
    d = parse_json(out)
    print("STACK set rc=%s ok=%s" % (rc, bool(d and d.get("ok"))), flush=True)
    run(["easyeda", "pcb", "save", "--window", c["window"], "--doc", c["doc"]], timeout_s=120)
    run(["easyeda", "doc", "reload", "--window", c["window"], "--doc", c["doc"]], timeout_s=180)
    rc2, out2, to2 = run(["easyeda", "pcb", "layers", "--window", c["window"],
                          "--doc", c["doc"]], timeout_s=120)
    open(p("layers_after6.txt", b), "w", encoding="utf-8").write(out2)
    ld = parse_json(out2)
    res = ld.get("result", {}) if isinstance(ld, dict) else {}
    n = res.get("copperLayerCount")
    types = res.get("layers", res.get("copperLayers"))
    print("STACK after save+reload copperLayerCount=%s layers=%s" %
          (n, json.dumps(types, ensure_ascii=False)[:400]), flush=True)
    if n != 6:
        raise SystemExit("stackup verification failed (copperLayerCount=%s)" % n)
    return True


# ---------- stage: route ----------
def fix_clearance(c, batch, d, attempt, rlog):
    """Rip up offending nets (fallback: whole batch) and reroute one at a time."""
    b = c["board"]
    bad = [n for n in clearance_nets(d)]
    targets = bad if bad else list(batch)
    print("  FIX-CLEARANCE attempt=%d bad=%s targets=%s" % (attempt, bad, targets), flush=True)
    rlog.write(json.dumps({"board": b, "event": "fix_clearance", "attempt": attempt,
                           "bad_nets": bad, "targets": targets}, ensure_ascii=False) + "\n")
    rlog.flush()
    for n in targets:
        run(["easyeda", "pcb", "rip-up", "--net", n, "--window", c["window"],
             "--doc", c["doc"]], timeout_s=180)
    for n in targets:
        rc, to, res, raw = autoroute(c, [n], 120, "fix")
        open(p("fix_%s.txt" % b.replace("/", "_"), b), "a", encoding="utf-8").write(
            "NET %s rc=%s timeout=%s\n%s\n" % (n, rc, to, raw))
    d2, to2 = save_reload_drc(c, "fix")
    return d2, to2


def stage_route(c, start=0, end=None, size=8, batch_budget=180):
    b = c["board"]
    bd = json.load(open(p("baseline_nets.json", b), encoding="utf-8"))
    nets = sorted(bd["signal_nets"].keys())
    if end is None:
        end = (len(nets) + size - 1) // size
    end = min(end, (len(nets) + size - 1) // size)
    prog = p("route_progress.jsonl", b)
    done = set()
    if os.path.exists(prog):
        for line in open(prog, encoding="utf-8"):
            try:
                e = json.loads(line)
                if e.get("clearance") == 0 and e.get("drc_ok"):
                    done.add(e["idx"])
            except Exception:
                pass
    rlog_path = p("route_events.jsonl", b)
    rlog = open(rlog_path, "a", encoding="utf-8")
    t_start = time.time()
    for idx in range(start, end):
        if idx in done:
            print("SKIP batch %02d (clearance=0 already)" % idx, flush=True)
            continue
        batch = nets[idx * size:(idx + 1) * size]
        if not batch:
            break
        t0 = time.time()
        rc, to, res, raw = autoroute(c, batch, batch_budget, "batch")
        succ = res.get("successNetsCount")
        failed = res.get("failedNets")
        open(p("batch_%02d.txt" % idx, b), "w", encoding="utf-8").write(
            "NETS: %s\nRC=%s TIMEOUT=%s SUCCESS=%s FAILED=%s\n\n%s\n" %
            (json.dumps(batch, ensure_ascii=False), rc, to, succ, failed, raw))
        print("BATCH %02d autoroute rc=%s timeout=%s success=%s failed=%s secs=%.1f" %
              (idx, rc, to, succ, failed, time.time() - t0), flush=True)
        # timeout/unknown write state: never blindly replay — confirm with save+reload+DRC
        d, drc_to = save_reload_drc(c, "batch%02d" % idx)
        clr = clr_of(d)
        conn = counts(d).get("Connection Error", -1)
        attempts = 0
        while clr > 0 and attempts < 3:
            attempts += 1
            d, drc_to = fix_clearance(c, batch, d, attempts, rlog)
            clr = clr_of(d)
            conn = counts(d).get("Connection Error", -1)
        open(p("batch_%02d_drc.json" % idx, b), "w", encoding="utf-8").write(
            json.dumps(d, ensure_ascii=False, indent=1) if d else "DRC_UNREADABLE")
        entry = {"board": b, "idx": idx, "nets": batch, "autoroute_rc": rc,
                 "autoroute_timeout": to, "successNetsCount": succ, "failedNets": failed,
                 "clearance": clr, "connection": conn,
                 "drc_ok": d is not None and conn >= 0,
                 "drc_timeout": drc_to, "fix_attempts": attempts,
                 "secs": round(time.time() - t0, 1)}
        log(prog, entry)
        gate_ok = clr == 0 and d is not None and conn >= 0
        print("BATCH %02d DRC clearance=%s connection=%s %s elapsed=%.1fs total=%.1fs" %
              (idx, clr, conn, "GATE_OK" if gate_ok else "GATE_FAIL(escalate)",
               time.time() - t0, time.time() - t_start), flush=True)
        if not gate_ok:
            rlog.write(json.dumps({"board": b, "event": "ABORT",
                                   "reason": "clearance_unresolved", "batch": idx},
                                  ensure_ascii=False) + "\n")
            rlog.close()
            raise SystemExit("Clearance still != 0 after fix attempts at batch %02d" % idx)
        time.sleep(12)
    rlog.close()
    print("ROUTE DONE board=%s elapsed=%.1fs" % (b, time.time() - t_start), flush=True)


# ---------- stage: retry ----------
def stage_retry(c, budgets=None, limit=None, exclude=None):
    b = c["board"]
    exclude = set(exclude or [])
    budgets = budgets or [100, 240]
    rlog = open(p("retry_progress.jsonl", b), "a", encoding="utf-8")
    solved_before = set()
    rp = p("retry_progress.jsonl", b)
    if os.path.exists(rp):
        for line in open(rp, encoding="utf-8"):
            try:
                e = json.loads(line)
                if e.get("pts_before") is not None and e.get("pts_after") == 0:
                    solved_before.add(e.get("net"))
            except Exception:
                pass
    t_start = time.time()
    attempted = 0
    chunk_stop = False
    for rnd, budget in enumerate(budgets):
        d, _, to = drc(c, save_raw=p("retry_r%d_drc.json" % rnd, b))
        clr = clr_of(d)
        un = signal_unrouted(d)
        print("RETRY ROUND %d budget=%ss signal nets left=%d pts=%d clearance=%s totalConn=%s" %
              (rnd, budget, len(un), sum(un.values()), clr, counts(d).get("Connection Error", -1)),
              flush=True)
        if clr != 0:
            raise SystemExit("retry entry clearance != 0; fix before retry")
        if not un:
            break
        for n, cnt in sorted(un.items(), key=lambda x: -x[1]):
            if n in exclude:
                print("  SKIP %s (excluded hard net)" % n, flush=True)
                continue
            if n in solved_before:
                print("  SKIP %s (solved in an earlier retry pass)" % n, flush=True)
                continue
            if limit is not None and attempted >= limit:
                print("RETRY_CHUNK_STOP after %d attempts (limit=%d)" % (attempted, limit),
                      flush=True)
                chunk_stop = True
                break
            attempted += 1
            t0 = time.time()
            rc, to, res, raw = autoroute(c, [n], budget, "retry")
            open(p("retry_nets.txt", b), "a", encoding="utf-8").write(
                "ROUND %d NET %s rc=%s timeout=%s\n%s\n" % (rnd, n, rc, to, raw))
            d2, to2 = save_reload_drc(c, "retry")
            clr2 = clr_of(d2)
            left = signal_unrouted(d2).get(n, 0)
            entry = {"board": b, "round": rnd, "net": n, "pts_before": cnt,
                     "pts_after": left, "clearance": clr2,
                     "total_conn": counts(d2).get("Connection Error", -1),
                     "secs": round(time.time() - t0, 1), "rc": rc, "timeout": to}
            log(p("retry_progress.jsonl", b), entry)
            print("  %s: %d->%d pts clr=%s totalConn=%s %.1fs" %
                  (n, cnt, left, clr2, entry["total_conn"], entry["secs"]), flush=True)
            if clr2 != 0:
                print("   clearance introduced -> rip-up + single-net reroute", flush=True)
                bad = clearance_nets(d2) or [n]
                for bn in bad:
                    run(["easyeda", "pcb", "rip-up", "--net", bn, "--window", c["window"],
                         "--doc", c["doc"]], timeout_s=180)
                rc2, to2, res2, raw2 = autoroute(c, [n], max(120, budget), "retry-fix")
                d3, to3 = save_reload_drc(c, "retry-fix")
                clr3 = clr_of(d3)
                print("   after fix clearance=%s totalConn=%s" %
                      (clr3, counts(d3).get("Connection Error", -1)), flush=True)
                entry2 = {"board": b, "round": rnd, "net": n, "fix": True,
                          "clearance_after_fix": clr3,
                          "total_conn_after_fix": counts(d3).get("Connection Error", -1)}
                log(p("retry_progress.jsonl", b), entry2)
                if clr3 != 0:
                    rlog.close()
                    raise SystemExit("retry clearance unresolved on net %s" % n)
        if chunk_stop:
            break
    if chunk_stop:
        rlog.close()
        return
    d, _, _ = drc(c, save_raw=p("retry_final_drc.json", b))
    left = signal_unrouted(d)
    if left:
        print("LEAVE-TO-USER signal nets: %s" % json.dumps(left, ensure_ascii=False), flush=True)
        json.dump(dict(left), open(p("leave_to_user.json", b), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    else:
        json.dump({}, open(p("leave_to_user.json", b), "w", encoding="utf-8"))
    print("RETRY DONE board=%s left=%d elapsed=%.1fs" %
          (b, len(left), time.time() - t_start), flush=True)
    rlog.close()


# ---------- stage: final ----------
def stage_final(c):
    b = c["board"]
    open_board(c)
    save_rc, save_out, save_to = run(["easyeda", "pcb", "save", "--window", c["window"],
                                      "--doc", c["doc"]], timeout_s=120)
    open(p("save.txt", b), "w", encoding="utf-8").write(save_out)
    run(["easyeda", "doc", "reload", "--window", c["window"], "--doc", c["doc"]], timeout_s=180)
    out_path = p("final.json", b)
    run(["easyeda", "pcb", "dump", "--include-copper", "--label", b + "_final",
         "--out", out_path, "--window", c["window"], "--doc", c["doc"]], timeout_s=180)
    if not os.path.exists(out_path):
        raise SystemExit("final dump failed")
    d, _, dto = drc(c, save_raw=p("final_drc.json", b))
    rc, out, to = run(["easyeda", "pcb", "check", "--json", "--strict",
                       "--window", c["window"], "--doc", c["doc"]], timeout_s=200)
    open(p("final_check.txt", b), "w", encoding="utf-8").write(out)
    chk = parse_json(out)

    save_obj = parse_json(save_out)
    saved_flag = bool(save_obj and save_obj.get("ok") is True and
                      (save_obj.get("result") or {}).get("saved") is True)
    snap = json.load(open(out_path, encoding="utf-8"))
    base = json.load(open(p("before.json", b), encoding="utf-8"))
    cop = snap.get("copper", {})
    un = signal_unrouted(d)
    lines = cop.get("lines", [])

    def key(comp):
        return (comp.get("primitiveId"), comp.get("designator"), comp.get("x"),
                comp.get("y"), comp.get("rotation"), comp.get("layer"))

    before_comps = {x.get("primitiveId"): key(x) for x in base.get("components", [])}
    after_comps = {x.get("primitiveId"): key(x) for x in snap.get("components", [])}
    comp_diff = [k for k in set(before_comps) | set(after_comps)
                 if before_comps.get(k) != after_comps.get(k)]
    angle = Counter()
    layers_used = set()
    widths = Counter()
    for ln in lines:
        x1, y1 = ln.get("x1"), ln.get("y1")
        x2, y2 = ln.get("x2"), ln.get("y2")
        layers_used.add(ln.get("layer"))
        w = ln.get("width")
        if w is not None:
            widths[round(float(w), 3)] += 1
        if None in (x1, y1, x2, y2):
            angle["unknown"] += 1
        elif abs(y2 - y1) < 1e-6:
            angle["H"] += 1
        elif abs(x2 - x1) < 1e-6:
            angle["V"] += 1
        else:
            import math
            a = math.degrees(math.atan2(abs(y2 - y1), abs(x2 - x1)))
            angle["45" if abs(a - 45) < 1.0 else "other"] += 1

    summary = {
        "board": b, "doc": c["doc"], "window": c["window"],
        "saved": saved_flag,
        "save_raw_head": save_out[:300],
        "baseline_counts": counts(parse_json(open(p("baseline_drc.json", b),
                                                   encoding="utf-8").read())),
        "final_counts": counts(d), "final_total": d.get("total") if d else None,
        "final_passed": d.get("passed") if d else None,
        "clearance": clr_of(d),
        "clearance_violation_rows": len([v for v in (d or {}).get("violations", [])
                                          if "clearance" in str(v.get("rule", "")).lower()]),
        "signal_unconnected_points": sum(un.values()),
        "signal_unconnected_nets": len(un),
        "signal_unconnected_detail": dict(un),
        "power_unconnected_points": sum(v for k, v in counts(d).items()
                                        if k == "Connection Error") - sum(un.values()),
        "lines": len(lines), "vias": len(cop.get("vias", [])),
        "pours": len(cop.get("pours", [])), "poured": len(cop.get("poured", [])),
        "regions": len(cop.get("regions", [])), "fills": len(cop.get("fills", [])),
        "copperLayers": snap.get("copperLayers"),
        "layers_used": sorted(layers_used),
        "angle_histogram": dict(angle), "width_histogram": dict(widths),
        "component_count": len(after_comps), "component_diffs": comp_diff,
        "outline_bbox_before": base.get("outline", {}).get("bbox"),
        "outline_bbox_after": snap.get("outline", {}).get("bbox"),
        "silk_before": len(base.get("silk", [])), "silk_after": len(snap.get("silk", [])),
        "check_counts": (chk or {}).get("counts", (chk or {}).get("summary")),
        "check_errors": (chk or {}).get("errors"),
        "check_clearance": (chk or {}).get("clearance"),
        "check_passed": (chk or {}).get("passed"),
        "check_raw_head": out[:300],
        "final_capture_sha256": snap.get("semanticSha256"),
        "partial": snap.get("partial"),
    }
    json.dump(summary, open(p("final_summary.json", b), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("FINAL %s: clearance=%s signal_pts=%d signal_nets=%d lines=%d vias=%d "
          "pours=%d comp_diff=%d outline_same=%s saved=%s" %
          (b, summary["clearance"], summary["signal_unconnected_points"],
           summary["signal_unconnected_nets"], summary["lines"], summary["vias"],
           summary["pours"], len(comp_diff),
           summary["outline_bbox_before"] == summary["outline_bbox_after"],
           summary["saved"]), flush=True)
    return summary


def main():
    ap = argparse.ArgumentParser()
    global CONFIG_FILE, OUT_DIR
    ap.add_argument("stage", choices=["init", "stack", "route", "retry", "final", "all",
                                      "resume_all"])
    ap.add_argument("--board", required=True)
    ap.add_argument("--config", default=None, help="board config json (default B03 config)")
    ap.add_argument("--out-dir", default=None, help="artifact directory (default script dir)")
    ap.add_argument("--window", default=WIN_DEFAULT)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--size", type=int, default=8)
    ap.add_argument("--budgets", default="100,240")
    ap.add_argument("--retry-limit", type=int, default=None)
    ap.add_argument("--batch-budget", type=int, default=180)
    ap.add_argument("--exclude", default="")
    ap.add_argument("--exclude-failed", action="store_true")
    a = ap.parse_args()
    if a.config:
        CONFIG_FILE = a.config if os.path.isabs(a.config) else os.path.join(HERE, a.config)
    if a.out_dir:
        OUT_DIR = a.out_dir if os.path.isabs(a.out_dir) else os.path.join(HERE, a.out_dir)
    os.makedirs(OUT_DIR, exist_ok=True)
    exclude = [x.strip() for x in a.exclude.split(",") if x.strip()]
    if a.exclude_failed:
        rp0 = p("retry_progress.jsonl", a.board)
        if os.path.exists(rp0):
            for line in open(rp0, encoding="utf-8"):
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if e.get("pts_before") is not None and e.get("pts_after", 0) > 0:
                    exclude.append(e.get("net"))
    c = cfg(a.board)
    c["window"] = a.window
    if a.stage == "init":
        stage_init(c)
    elif a.stage == "stack":
        stage_stack(c)
    elif a.stage == "route":
        stage_route(c, a.start, a.end, a.size, a.batch_budget)
    elif a.stage == "retry":
        stage_retry(c, [int(x) for x in a.budgets.split(",") if x.strip()],
                    a.retry_limit, exclude)
    elif a.stage == "final":
        stage_final(c)
    elif a.stage == "resume_all":
        stage_route(c, a.start, a.end, a.size, a.batch_budget)
        stage_retry(c, [int(x) for x in a.budgets.split(",") if x.strip()],
                    a.retry_limit, exclude)
        stage_final(c)
    else:
        stage_init(c)
        stage_stack(c)
        stage_route(c, a.start, a.end, a.size, a.batch_budget)
        stage_retry(c, [int(x) for x in a.budgets.split(",") if x.strip()],
                    a.retry_limit, exclude)
        stage_final(c)


if __name__ == "__main__":
    main()
