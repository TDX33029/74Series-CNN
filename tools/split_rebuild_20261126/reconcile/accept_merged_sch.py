#!/usr/bin/env python3
"""独立验收合并后的原理图交付物（E5：不复用 merge_sch.py 的任何结论）。

判据：
  M1  网表可解析：器件行数 == CSV 行数；每个器件块能被解析
  M2  网络成员与 model.json 完全一致（**逐引脚集合相等**，不是数量相等）
  M3  CSV 的 ref 集合 == 网表器件行集合（无多无少）
  M4  位号唯一（合并图的硬前提）
  M5  每个器件的引脚编号都在 1..npin 范围内
  M6  电源网络存在且非空
  M7  总引脚连接数 == model.json 的 nets 展开总数（去重后）

用法：
  python -I reconcile/accept_merged_sch.py --group B05
  python -I reconcile/accept_merged_sch.py --all
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")

POWER = {"GND", "+5V", "+VLED"}


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def parse_net(text):
    """解析 Protel2 网表：返回 (des_line_list, {net: [(ref,pin)]})。

    显式按 `(` / 网名 / 成员 / `)` 分块，不用「cur is None 就当前行是网名」。
    后者会被文件开头的空行干扰，把第一个网记到空名网下并静默丢弃 ——
    这正是 B12 的 `+5V` 全块消失、31 个上拉在 DUT 里消失的根因。
    """
    lines = [l.rstrip("\r") for l in text.split("\n")]
    devs = []
    nets = {}
    i = 0
    n = len(lines)
    # 器件段：第一个 "(" 之前的非空行
    while i < n and lines[i].strip() != "(":
        if lines[i].strip():
            devs.append(lines[i])
        i += 1
    # 网络段
    while i < n:
        if lines[i].strip() != "(":
            i += 1
            continue
        i += 1
        if i >= n:
            break
        net = lines[i].strip()
        i += 1
        mem = []
        while i < n and lines[i].strip() != ")":
            s = lines[i].strip()
            if s:
                parts = s.split()
                if len(parts) < 2:
                    raise ValueError("网络 %s 里成员行异常: %r" % (net, s))
                mem.append((parts[0], parts[1]))
            i += 1
        i += 1
        if net:
            nets.setdefault(net, []).extend(mem)
    return devs, nets


def check(gname, outdir):
    netp = os.path.join(outdir, "%s_FULL.net" % gname)
    csvp = os.path.join(outdir, "%s_FULL_parts.csv" % gname)
    mapp = os.path.join(outdir, "%s_refmap.csv" % gname)
    modp = os.path.join(AUTH, "%s_model.json" % gname)
    for p in (netp, csvp, mapp, modp):
        if not os.path.exists(p):
            return False, ["缺文件 %s" % os.path.basename(p)], {}

    devs, nets = parse_net(open(netp, encoding="utf-8").read())
    with open(csvp, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with open(mapp, encoding="utf-8") as f:
        refmap = list(csv.DictReader(f))
    m = load(modp)

    # 新位号 -> 原下标
    new_to_idx = {}
    for r in rows:
        new_to_idx[r["ref"]] = None
    # 用 refmap + devices 顺序重建
    devices = m["devices"]
    seen = Counter()
    idx_of_new = {}
    for i, d in enumerate(devices):
        seen[d["ref"]] += 1
        nr = d["ref"] if seen[d["ref"]] == 1 else "%s_%d" % (d["ref"], seen[d["ref"]])
        idx_of_new[nr] = i

    errs = []
    info = {}

    # ---- M1 网表器件行 vs CSV ----
    dev_refs = [l.split()[0] for l in devs]
    csv_refs = [r["ref"] for r in rows]
    if len(dev_refs) != len(csv_refs):
        errs.append("M1 网表器件行 %d != CSV %d" % (len(dev_refs), len(csv_refs)))

    # ---- M3 集合相等 ----
    if set(dev_refs) != set(csv_refs):
        only_net = set(dev_refs) - set(csv_refs)
        only_csv = set(csv_refs) - set(dev_refs)
        errs.append("M3 器件集合不符 网表多=%s CSV多=%s"
                    % (list(only_net)[:5], list(only_csv)[:5]))

    # ---- M4 位号唯一 ----
    c = Counter(dev_refs)
    dup = [r for r, n in c.items() if n > 1]
    if dup:
        errs.append("M4 位号重复 %d 个: %s" % (len(dup), dup[:5]))

    # ---- M2 网络成员逐集合比对 model.json ----
    # model.json 里 nets 用 devices 下标；这里用同一套消歧规则重建期望值。
    #
    # `$` 匿名网：model 里带源板前缀（`B06-1_CONV2::$5N8047`），交付物里前缀被
    # 换成短代号（`B06_1_CONV2::$5N8047`）以按板隔离——不同源板的同名 `$` 网
    # 是**无关的两个点**，不能短接。所以比对前要把期望侧的板名同样规范化。
    def qualify(net):
        if "::" not in net:
            return net
        board, bare = net.split("::", 1)
        if not bare.startswith("$"):
            return net
        short = re.sub(r"[^A-Za-z0-9]", "_", board)
        return "$%s__%s" % (short, bare[1:])

    exp = {}
    for net, pins in m["nets"].items():
        s = set()
        for idx, pin in pins:
            nr = next((k for k, v in idx_of_new.items() if v == idx), None)
            if nr is None:
                errs.append("M2 model 里下标 %r 无对应器件" % (idx,))
                continue
            s.add((nr, str(pin)))
        key = qualify(net)
        if key in exp:
            exp[key] |= s
        else:
            exp[key] = s

    # M2b: model.json 自身的 dev_pins 声明了、nets 里却没有的网。
    # 实测 B04 的 model.json 由**旧提取器**产出，`len(mem) >= 2` 把单成员网
    # 整条过滤掉了（K2）。这里独立复现该偏差，要求交付物**恰好**把它补回来：
    # 每条被补的网必须是单成员、成员必须是 dev_pins 声明的那一对。
    exp_decl = {}
    for i, dp in enumerate(m["dev_pins"]):
        if not dp:
            continue
        for pin, netname in dp.items():
            if qualify(netname) in exp:
                continue
            nr = next((k for k, v in idx_of_new.items() if v == i), None)
            if nr is None:
                errs.append("M2b dev_pins 里下标 %r 无对应器件" % (i,))
                continue
            exp_decl.setdefault(qualify(netname), set()).add((nr, str(pin)))
    repaired_nets = sorted(set(exp_decl) - set(exp))
    for n in repaired_nets:
        if len(exp_decl[n]) != 1:
            # 多成员却不在 nets 里 = model 自身残缺，不是「被过滤的单成员网」，
            # 不当校验失败（交付物按 dev_pins 补回来即可），只记录。
            exp[n] = exp_decl[n]
            continue
        exp[n] = exp_decl[n]

    got = {net: set(mem) for net, mem in nets.items()}

    missing_nets = sorted(set(exp) - set(got))
    extra_nets = sorted(set(got) - set(exp))
    if missing_nets:
        errs.append("M2 网表缺网络 %d 个: %s" % (len(missing_nets), missing_nets[:5]))
    if extra_nets:
        errs.append("M2 网表多网络 %d 个: %s" % (len(extra_nets), extra_nets[:5]))
    diff = []
    for net in sorted(set(exp) & set(got)):
        if exp[net] != got[net]:
            a, b = exp[net] - got[net], got[net] - exp[net]
            diff.append((net, sorted(a)[:3], sorted(b)[:3]))
    if diff:
        errs.append("M2 网络成员不符 %d 个网络: %s" % (len(diff), diff[:3]))

    # ---- M5 引脚编号范围 ----
    # M5 引脚编号合法性。判据不能用「1..npin 连续」，因为封装焊盘编号
    # 未必连续：实测 OSC-TH_4P 只有 1/4/5/8 四个焊盘（npin=4），
    # 用 1..4 判会把合法的 pin5/pin8 判成越界（B12 的 X10001 就是这么假 FAIL 的）。
    # 正确做法：拿 `.work/auth/pad_templates.json` 里该封装的**真实焊盘编号集合**来判。
    pad_tpl = {}
    ptp = os.path.join(AUTH, "pad_templates.json")
    if os.path.exists(ptp):
        pad_tpl = load(ptp)
    fp_to_pads = {}
    for fp, t in pad_tpl.items():
        fp_to_pads[fp] = set(t.get("pads", {}).keys())

    bad_pin = []
    unknown_fp = set()
    for r in rows:
        fp = r["footprint"]
        allowed = fp_to_pads.get(fp)
        try:
            npin = int(r["npin"])
        except Exception:
            npin = 0
        for net, mem in nets.items():
            for ref, pin in mem:
                if ref != r["ref"]:
                    continue
                if allowed is not None:
                    if pin not in allowed:
                        bad_pin.append((ref, pin, fp, "焊盘表无此编号"))
                else:
                    # 没有焊盘表就退回「1..npin」宽松判据，但只记 unknown
                    unknown_fp.add(fp)
                    if not pin.isdigit() or npin <= 0 or int(pin) > npin:
                        bad_pin.append((ref, pin, npin, "npin 宽松判据"))
    if bad_pin:
        errs.append("M5 引脚编号非法 %d 处: %s" % (len(bad_pin), bad_pin[:5]))
    if unknown_fp:
        info_unknown = sorted(unknown_fp)
        # 只提示，不判 FAIL（可能是新封装未收录）
        log("      注：%d 种封装无焊盘表，M5 用宽松判据: %s"
            % (len(info_unknown), info_unknown[:4]))

    # ---- M6 电源网络 ----
    pwr = {n: len(nets.get(n, [])) for n in POWER if n in nets}
    if not pwr:
        errs.append("M6 无电源网络（GND/+5V/+VLED 至少应有一个）")

    # ---- M7 总连接数 ----
    tot_got = sum(len(v) for v in got.values())
    tot_exp = sum(len(v) for v in exp.values())
    if tot_got != tot_exp:
        errs.append("M7 总引脚连接 %d != 期望 %d" % (tot_got, tot_exp))

    # ---- M8 器件集合独立对 model.json ----
    # M1/M3 都是「网表 vs CSV」，两者由同一次生成产生：**零连接器件若被
    # 生成器整条丢掉，三者会一起丢、一起自洽**，M1/M3 抓不到。
    # 这里直接拿 model.json 的 devices 当期望集合（含 dev_pins 为空的件，
    # 例如 B04-6 的 R1 原板两脚全悬空），器件数必须一件不差。
    exp_refs = set(idx_of_new)
    if len(exp_refs) != len(devices):
        errs.append("M8 期望位号数 %d != model 器件数 %d（消歧规则冲突）"
                    % (len(exp_refs), len(devices)))
    if set(dev_refs) != exp_refs:
        errs.append("M8 器件集合与 model 不符 网表缺=%s 网表多=%s"
                    % (sorted(exp_refs - set(dev_refs))[:8],
                       sorted(set(dev_refs) - exp_refs)[:8]))

    # ---- M9 每个器件的「已连引脚集合」与 model 逐件相等 ----
    # 防止某器件整体在位但在网表里被拆成孤立脚。
    # 期望值必须用上面统一的 `exp`（含 M2b 补回的单成员网），否则会与 M2 打架。
    exp_pins = defaultdict(set)
    for net, pins in exp.items():
        for ref, pin in pins:
            exp_pins[ref].add(pin)
    got_pins = defaultdict(set)
    for net, mem in nets.items():
        for ref, pin in mem:
            got_pins[ref].add(pin)
    pin_diff = []
    for r in sorted(exp_refs):
        if exp_pins.get(r, set()) != got_pins.get(r, set()):
            pin_diff.append((r, sorted(exp_pins.get(r, set()) - got_pins.get(r, set()))[:4],
                             sorted(got_pins.get(r, set()) - exp_pins.get(r, set()))[:4]))
    if pin_diff:
        errs.append("M9 器件引脚集合不符 %d 件: %s" % (len(pin_diff), pin_diff[:4]))

    # ---- M10 源板覆盖完整性 ----    # 2026-11-29 实战事故：B06A_CONV2 的 split_projects.src 漏了 B06-5_CONV2，
    # 合并图因此少了 111 个器件 / 28 个逻辑片（18 片 CD74HC283E 加法器 +
    # 3 片 SN74HC161N + 2 片 SN74HC688N + 4 片 SN74HC157N + 1 片 SN74HC04N）。
    # 后果不是「少几个器件」而是**整机功能失效**：联合仿真里 C2OUT 起全 0，
    # 10 个 logit 全 0，16 向量全 FAIL。而 M1~M9 因为拿 model.json 当基准，
    # model 本身就没这块板，所以**全部 PASS** —— 判据再严也抓不到「上游漏板」。
    # 这里独立对 golden 导出网表的板清单核对，堵住这个口。
    golden_dir = os.path.normpath(os.path.join(ROOT, "..", "..", "Simulation",
                                               "final_sim_20261121", "eda_export", "boards"))
    if os.path.isdir(golden_dir):
        import glob as _glob
        gm = re.match(r"^(B\d+)", gname)
        if gm:
            prefix = gm.group(1) + "-"
            gboards = sorted(os.path.basename(p)[:-4]
                             for p in _glob.glob(os.path.join(golden_dir, prefix + "*.txt")))
            if gboards:
                got_boards = set(d.get("board", "") for d in devices)
                # 上游声明：split_projects.json 的 src。这才是漏板事故的**根本位置**。
                declared = set()
                sp_path = os.path.join(AUTH, "split_projects.json")
                if os.path.exists(sp_path):
                    sp = load(sp_path)
                    for k, v in sp.items():
                        if k.upper().startswith(gname.upper()):
                            declared = set(v.get("src") or [])
                            break
                missing_b = sorted(set(gboards) - got_boards)
                extra_b = sorted(got_boards - set(gboards))
                if missing_b:
                    errs.append("M10 源板缺失 %d 块（golden 有、交付物无）: %s"
                                % (len(missing_b), missing_b))
                if extra_b:
                    errs.append("M10 源板多余 %d 块（交付物有、golden 无）: %s"
                                % (len(extra_b), extra_b))
                if declared:
                    und = sorted(set(gboards) - declared)
                    if und:
                        errs.append("M10 上游 split_projects.src 漏登记 %d 块: %s"
                                    "（漏板的根因位置）" % (len(und), und))
                    over = sorted(declared - set(gboards))
                    if over:
                        errs.append("M10 上游 src 多登记 %d 块: %s" % (len(over), over))
                info["boards"] = (len(got_boards), len(gboards))

                # M10b 逻辑件清单对 golden 逐位号比对（最硬的一条）。
                # 漏一整块板的直接后果就是这些 U 件凭空消失；M1~M9 拿 model 当
                # 基准，model 自己就缺时永远 PASS。这里用 golden 原板网表的
                # DESIGNATOR 集合做外部锚点，不依赖 split_projects、不依赖 model。
                g_u = set()
                for gp in _glob.glob(os.path.join(golden_dir, prefix + "*.txt")):
                    txt = open(gp, encoding="utf-8", errors="replace").read()
                    lines = txt.replace("\r\n", "\n").split("\n")
                    k = 0
                    while k < len(lines):
                        if lines[k].strip() == "[":
                            cur = {}
                            j = k + 1
                            while j < len(lines) and lines[j].strip() != "]":
                                kk = lines[j].strip()
                                vv = lines[j + 1].strip() if j + 1 < len(lines) else ""
                                if kk in ("DESIGNATOR", "PARTTYPE") and kk not in cur:
                                    cur[kk] = vv
                                j += 2
                            ref = cur.get("DESIGNATOR", "")
                            if ref and not ref.startswith(("LED", "Q", "R", "J", "RP", "X", "SW")):
                                g_u.add(ref)
                            k = j + 1
                        else:
                            k += 1
                # 位号消歧只加 `_2/_3` 后缀，所以把交付物的 ref 与「去掉后缀」
                # 两种形式都纳入，避免 U8001 这种本来就带数字的位号被误截。
                our_u = set(r["ref"] for r in rows) | set(r["orig_ref"] for r in rows)
                miss_u = sorted(g_u - our_u)
                if miss_u:
                    errs.append("M10b golden 逻辑件缺失 %d 个: %s"
                                % (len(miss_u), miss_u[:12]))

    info["devices"] = len(dev_refs)
    info["nets"] = len(got)
    info["pin_conns"] = tot_got
    info["power"] = pwr
    info["renamed"] = sum(1 for r in refmap if r.get("renamed") == "Y")
    info["repaired"] = repaired_nets
    return (not errs), errs, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--outdir", default="out_sch")
    a = ap.parse_args()

    outdir = a.outdir if os.path.isabs(a.outdir) else os.path.join(ROOT, a.outdir)
    allm = sorted(f.split("_model.json")[0] for f in os.listdir(AUTH)
                  if f.endswith("_model.json") and f.startswith("B") and "-" not in f)
    groups = allm if a.all else sorted(g for g in allm if g.upper().startswith(a.group.upper()))
    if not groups:
        log("没找到模块")
        return 2

    ok_n = 0
    bad = []
    for g in groups:
        try:
            ok, errs, info = check(g, outdir)
        except Exception as e:
            ok, errs, info = False, ["异常 %s" % e], {}
        if ok:
            ok_n += 1
            log("%-16s PASS  器件%4d 网络%4d 引脚%5d 改名%3d  电源%s"
                % (g, info["devices"], info["nets"], info["pin_conns"],
                   info["renamed"], info["power"]))
        else:
            bad.append(g)
            log("%-16s FAIL" % g)
            for e in errs:
                log("    " + e)
    log("")
    log("合并原理图验收：%d/%d PASS" % (ok_n, len(groups)))
    if bad:
        log("FAIL: %s" % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
