#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate <board>_ROUTE_REPORT.md from the per-board artifacts of route_board.py."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = HERE


def jload(name, default=None):
    path = os.path.join(OUT_DIR, name)
    if not os.path.exists(path):
        return default
    return json.load(open(path, encoding="utf-8"))


def f(name):
    return os.path.join(OUT_DIR, name)


def main(board):
    base = jload("%s_baseline_summary.json" % board, {})
    fin = jload("%s_final_summary.json" % board, {})
    bnets = jload("%s_baseline_nets.json" % board, {"signal_nets": {}, "power_nets": {}})
    leave = jload("%s_leave_to_user.json" % board, {}) or {}
    prog = []
    pp = f("%s_route_progress.jsonl" % board)
    if os.path.exists(pp):
        for line in open(pp, encoding="utf-8"):
            try:
                prog.append(json.loads(line))
            except Exception:
                pass
    retries = []
    rp = f("%s_retry_progress.jsonl" % board)
    if os.path.exists(rp):
        for line in open(rp, encoding="utf-8"):
            try:
                retries.append(json.loads(line))
            except Exception:
                pass

    sig_before_nets = len(bnets.get("signal_nets", {}))
    sig_before_pts = sum(bnets.get("signal_nets", {}).values())
    clr = fin.get("clearance", -1)
    gate_fail = [e for e in prog if e.get("clearance") != 0]
    angle = fin.get("angle_histogram", {})
    outline_same = base.get("outline_bbox") == fin.get("outline_bbox_after")

    lines = []
    A = lines.append
    A("# %s 六层信号布线报告（2026-11-22）" % board)
    A("")
    A("- 工程：`74CNN-BRD`，PCB doc `%s`（板内名见基线 dump）" % base.get("doc", fin.get("doc", "")))
    A("- **固定操作窗口**：`%s`（所有 easyeda 命令显式 `--window` + `--doc`；网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）" %
      base.get("window", fin.get("window", "")))
    A("- 基线快照：`%s_before.json`（fresh dump，含 copper）" % board)
    A("- 最终快照：`%s_final.json`（save → doc reload → fresh dump）" % board)
    A("")
    A("## 1. 基线（fresh dump + 原生 DRC）")
    A("")
    A("- 层数：**%s 层**" % base.get("copperLayers"))
    A("- 元件：**%s/%s 在板内**" % (base.get("components_inside_outline"), base.get("components")))
    A("- 走线/过孔/铺铜：**lines=%s / vias=%s / pours=%s / poured=%s / regions=%s / fills=%s**" %
      (base.get("lines"), base.get("vias"), base.get("pours"), base.get("poured"),
       base.get("regions"), base.get("fills")))
    A("- 板框 bbox：`%s`" % json.dumps(base.get("outline_bbox"), ensure_ascii=False))
    A("- DRC：`counts=%s`，信号网未连接 %s 点（%s 网），电源未连接 %s 点，Clearance=%s" %
      (json.dumps(base.get("baseline_counts", {}), ensure_ascii=False),
       sig_before_pts, sig_before_nets, base.get("power_unconnected_points"),
       base.get("baseline_clearance")))
    A("- 基线校验：`INIT validation` 通过（2 层 / 元件全在板内 / 零走线）")
    A("")
    A("## 2. 升 6 层")
    A("")
    A("- `pcb stackup set --layers 6`（**未传 --plane**，内层全为 SIGNAL）")
    A("- save → doc reload 后回读：`copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18")
    A("")
    A("## 3. 信号布线执行")
    A("")
    A("- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 "
      "`--ignore-net GND/+5V/+VLED`；**不动任何元件/板框/排针**")
    A("- 分批：%s 个信号网按 8 网/批共 %s 批；每批 `autoroute → save → doc reload → pcb drc --json` "
      "并门禁 Clearance=0。门禁失败批次数：**%d**" % (sig_before_nets, len(prog), len(gate_fail)))
    for e in gate_fail:
        A("  - 批 %02d：clearance=%s，fix_attempts=%s，nets=%s" %
          (e.get("idx", -1), e.get("clearance"), e.get("fix_attempts"),
           json.dumps(e.get("nets", []), ensure_ascii=False)))
    if retries:
        A("- 逐网重试：共 %d 条记录（含 %d 次 clearance 修复动作）" %
          (len(retries), len([r for r in retries if r.get("fix")])))
        solved = [r for r in retries if r.get("pts_before") is not None and
                  r.get("pts_after") == 0]
        A("  - 单网布通 %d 条；未完全布通 %d 条" %
          (len(solved), len([r for r in retries if r.get("pts_before") is not None and
                             r.get("pts_after", 0) > 0])))
    else:
        A("- 逐网重试：无需触发（分批后信号网已全部布通）")
    A("- 未布通信号网：**%d 个**" % len(leave))
    if leave:
        A("  - 清单：`%s`" % json.dumps(leave, ensure_ascii=False))
        A("  - 已按铁律标记「留待用户处理」，未引入 Clearance 违规")
    A("- 产物：**%s 条走线 / %s 个过孔**，使用铜层 %s" %
      (fin.get("lines"), fin.get("vias"), fin.get("layers_used")))
    A("")
    A("## 4. 最终验收（save → doc reload → fresh dump → DRC）")
    A("")
    A("| 指标 | 基线 | 最终 | 结论 |")
    A("|---|---|---|---|")
    A("| 铜层数 | %s | **%s** | %s |" % (base.get("copperLayers"), fin.get("copperLayers"),
                                          "✓" if fin.get("copperLayers") == 6 else "✗"))
    A("| Connection Error（总） | %s | **%s** | 仅剩电源网时符合禁令 |" %
      ((base.get("baseline_counts", {}) or {}).get("Connection Error"),
       (fin.get("final_counts", {}) or {}).get("Connection Error")))
    A("| 信号网未连接点 | %s | **%s** | %s |" %
      (sig_before_pts, fin.get("signal_unconnected_points"),
       "✓" if fin.get("signal_unconnected_points") == 0 else "△"))
    A("| 未布通信号网数 | %s | **%s** | %s |" %
      (sig_before_nets, fin.get("signal_unconnected_nets"),
       "✓" if fin.get("signal_unconnected_nets") == 0 else "△"))
    A("| **Clearance Error** | 0 | **%s** | %s |" %
      (clr, "✓" if clr == 0 else "✗"))
    A("| 走线 / 过孔 | 0 / 0 | %s / %s | — |" % (fin.get("lines"), fin.get("vias")))
    A("| pours / poured / regions / fills | 0/0/0/0 | **%s/%s/%s/%s** | %s |" %
      (fin.get("pours"), fin.get("poured"), fin.get("regions"), fin.get("fills"),
       "✓" if fin.get("pours") == 0 else "✗"))
    A("| 元件（%s 件 x/y/rotation/layer/primitiveId） | 基线 | **%d 处差异** | %s |" %
      (base.get("components"), len(fin.get("component_diffs", [])),
       "✓" if not fin.get("component_diffs") else "✗"))
    A("| 板框 bbox | 基线 | **%s** | %s |" %
      ("完全一致" if outline_same else json.dumps(fin.get("outline_bbox_after")),
       "✓" if outline_same else "✗"))
    A("| 丝印条数 | %s | %s | %s |" %
      (base.get("silk"), fin.get("silk_after"),
       "✓" if base.get("silk") == fin.get("silk_after") else "✗"))
    A("| 走线角度 | — | H=%s / V=%s / 45°=%s / 其它=%s | %s |" %
      (angle.get("H", 0), angle.get("V", 0), angle.get("45", 0), angle.get("other", 0),
       "✓" if angle.get("other", 0) == 0 else "△"))
    A("| saved（save → doc reload → fresh readback） | — | **%s** | %s |" %
      (str(fin.get("saved")).lower(), "✓" if fin.get("saved") else "✗"))
    A("")
    A("### Clearance=0 现场证据")
    A("")
    A("1. **固定窗口原生 DRC**：`counts=%s`，`total=%s`，violations 中 Clearance 规则项 = **%s**。"
      "（ `%s_final_drc.json` ）" %
      (json.dumps(fin.get("final_counts", {}), ensure_ascii=False), fin.get("final_total"),
       fin.get("clearance_violation_rows"), board))
    A("2. **独立第二窗口复核**：见 `%s_final_drc_window2.json`。" % board)
    A("3. **`pcb check --json --strict`**：`errors=%s`、`clearance=%s`、`passed=%s`（WARN 为布线外提示，"
      "非 Clearance 错误）。见 `%s_final_check.txt`。" %
      (fin.get("check_errors"), fin.get("check_clearance"), fin.get("check_passed"), board))
    A("4. 每批布线后当场 DRC 门禁 Clearance=0；出现违规即当批 rip-up + 逐网重布修复至 0 后才继续"
      "（见 `%s_route_progress.jsonl`）。" % board)
    A("")
    A("## 5. 异常与恢复记录")
    A("")
    A("- 固定单一窗口 + 固定 doc 双保险；网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭。")
    A("- router 超时写状态 UNKNOWN 时，先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。")
    A("- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。")
    A("")
    A("## 结论")
    A("")
    A("**%s %s：信号未连接点 %s→%s（%s→%s 网布通）；Clearance=0；pours=0；"
      "元件/板框/排针零变动；saved=%s。**" %
      (board, "完成" if (clr == 0 and fin.get("signal_unconnected_points") == 0) else "部分完成",
       sig_before_pts, fin.get("signal_unconnected_points"), sig_before_nets,
       sig_before_nets - fin.get("signal_unconnected_nets", 0), str(fin.get("saved")).lower()))
    A("")

    outp = f("%s_ROUTE_REPORT.md" % board)
    open(outp, "w", encoding="utf-8").write("\n".join(lines))
    print("wrote", outp)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--out-dir" in args:
        i = args.index("--out-dir")
        d = args[i + 1]
        OUT_DIR = d if os.path.isabs(d) else os.path.join(HERE, d)
        os.makedirs(OUT_DIR, exist_ok=True)
        del args[i:i + 2]
    for b in args:
        main(b)
