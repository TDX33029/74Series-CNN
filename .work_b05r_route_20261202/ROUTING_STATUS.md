# B05R~B10R 布线进度（2026-12-02）

工程 uuid
- B05R_POOL1 2a6c04d9a5634c1a9af943051daac1b3  (4 板)
- B06R_CONV2  e454e80a3103434389e53635d4a89db0  (10 板)
- B07R_POOL2  78a055e2e4a14292a593ca57aec5a066  (4 板)
- B08R_FC1    197637d5cdfa4d5cbfd230d61ead03b7  (12 板)
- B09R_FC2    dd45b3642e5d47e3ac763f4cfff3b711  (12 板)
- B10R_ARGMAX 5e8116b7091c4a7cbbeb685238d0ff3b  (4 板)

共 46 板，全部六层、板框已画、初始 0 走线（2026-12-02 dump 实测）。

流水线
1) `route_board.py <dump> <outdir>`：路由器 r1（iters 8）→ 独立校验 → 定点重布（only+rip）
2) 验收判据：`verify_plan.py` errors=0 且 failed=0（via-track 已按真实 5.98 mil）
3) 写入：`apply_plan.py <win> <proj> <pcb> <plan> <chunk> <tag>`，
   工程必须先 `project open`（K32），每块 apply 后 save+reload，块量 ≤15~20 网
4) 每板留 `apply_apply_summary.json`（tracks/vias/DRC 原始计数）

已写入并通过真实 DRC（Clearance=0）：
- B06A-1_CONV2：825 线 / 130 孔，仅电源网 Connection Error 54

B04 组（74CNN-BRD-1129）：
- 11 板全部 Clearance=0
- 板 4 已补满 121/121
- 板 5 剩 7 个双焊盘网（A2_1 A2_2 A2_5 A2_6 B2_0 B2_3 B2_5）—— 多次 rip-up 重布仍失败，
  属 F2「难网留待用户处理」
- 板 2 剩 24 个 LED 网、板 8 剩 12 个 LED 网（LED 最低优先级，按要求留用户）
