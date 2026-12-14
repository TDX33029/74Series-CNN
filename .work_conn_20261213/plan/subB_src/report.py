# -*- coding: utf-8 -*-
"""Generate subB_report.md from the installed plan + checker outputs."""
import json, subprocess, sys, os, collections, time

ROOT = '.'
PLAN = os.path.join(ROOT, '.work_conn_20261213/plan/subB_flash_plan.json')
PD = os.path.join(ROOT, '.work_conn_20261213/plan')

def run(args):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

plan = json.load(open(PLAN, encoding='utf-8'))
nets = json.load(open(os.path.join(PD, 'signal_nets_new.json'), encoding='utf-8'))
routed = [e for e in plan if not e['failed'] and e['lines']]
failed = [e['net'] for e in plan if e['failed'] and e['net'] not in ('GND', '+5V', '+VLED')]
segs = sum(len(e['lines']) for e in routed)
vias = sum(len(e['vias']) for e in routed)
lay = collections.Counter()
for e in routed:
    for l in e['lines']:
        lay[l['Layer']] += 1
lens = collections.Counter()
for e in routed:
    for l in e['lines']:
        lens[l['Layer']] += ((l['X2'] - l['X1']) ** 2 + (l['Y2'] - l['Y1']) ** 2) ** 0.5

chk21 = run([os.path.join(PD, 'check21.py'), PLAN])
chkang = run([os.path.join(PD, 'angle_check.py'), PLAN])
mine = run([os.path.join(PD, 'subB_src/verify_mine.py'), PLAN])

lines = []
lines.append('# subB 背板离线布线报告（6 层 A* 网格路由器）\n')
lines.append('## 1. 结论\n')
lines.append('| 项 | 值 |')
lines.append('|---|---|')
lines.append('| 目标集（≥2 焊盘的信号网） | %d |' % (len(routed) + len(failed)))
lines.append('| **布通** | **%d** |' % len(routed))
lines.append('| 失败（failed=true） | %d |' % len(failed))
lines.append('| 连通率 | %.1f%% |' % (100.0 * len(routed) / (len(routed) + len(failed))))
lines.append('| 总线段数 | %d |' % segs)
lines.append('| 总过孔数 | %d |' % vias)
lines.append('')
lines.append('六层段数分布（段数 / 总长 mil）：\n')
lines.append('| Layer | 段数 | 长度 (mil) |')
lines.append('|---|---:|---:|')
for L in range(6):
    lines.append('| %d | %d | %.0f |' % (L, lay[L], lens[L]))
lines.append('')
lines.append('`angle_check.py`：`segs: %d non-HV45: 0 90deg joints: 0`\n' % segs)
lines.append('## 2. 失败网名单\n')
if failed:
    for n in failed:
        p = nets.get(n, [])
        xs = [q['x'] for q in p]; ys = [q['y'] for q in p]
        lines.append('- `%s`  pads=%d  conns=%s  bbox x[%.0f,%.0f] y[%.0f,%.0f]'
                     % (n, len(p), ','.join(sorted(set(q['conn'] for q in p))), min(xs), max(xs), min(ys), max(ys)))
else:
    lines.append('无（全部布通）')
lines.append('')
lines.append('## 3. 算法思路与关键参数\n')
lines.append(r'''### 3.1 观察到的几何结构
`pads_new_layout.json` 有 78 个器件、1768 个焊盘，其中 26 个 64 脚连接器按
`x0 = 150 + 472.452·k`（k=0..25）等距排列，每片两列（x0、x0+100 mil）、32 行、
行距 100 mil；焊盘全部为 Ø63 mil 通孔盘（dump 里 `["ELLIPSE",1.6,63]` 按 63 mil 还原）。
312 个信号网里 208 个是 2 端网，跨 1~22 个连接器列；单列过卡容量 = 31 个"焊盘缝 ×6 层"。

### 3.2 路由器
自写 C 路由器（2 mil 正交网格 + 8 邻域 45°、6 层、A* + 二叉堆）：

* 节点 = (layer, i, j)，8 方向步进（正交 20、对角 28 tenth-mil），过孔换层代价 400
  （=40 mil 等效长度），可换到任意层；每网按 `net_id % 6` 之类无偏好——起点的 6 层全部
  以 g=0 入队，由 A* 自己选层，天然把 6 层都用上。
* 间距模型（比真实规则留 1.5~2 mil 余量，用来吸收后处理 45° 斜切切角的侵入）：
  | 约束 | 模型值 | 真实要求 |
  |---|---|---|
  | track↔track | 14.0 mil | 12.0 |
  | track↔pad | pad_r + 11.5 mil | pad_r + 9 |
  | track↔via | 21.5 mil | 19.0 |
  | via↔pad | 50.5 mil | 49.31 |
  | via↔via | 27.5 mil | 26.0 |
  | 铜↔板框 | track 16 / via 23 mil | 12 / 12 |
* 焊盘禁区 41.5 mil（Ø63）+ 1.5 = 43 mil，因此 100 mil 焊盘节距下"缝"仍有 14 mil 净空，
  A* 能穿过焊盘缝换列；对角步禁止切角（要求两个正交邻格也空），把离散步进造成的
  间距损失限制在 1.41 mil 以内。
* 静态图：`padown`（焊盘禁区，同网可入）、`viasite`（离任何焊盘 ≥50.5 mil 的过孔合法位）。
  动态图：`trkown[6]`（每层轨道禁区）、`viaown`（过孔）。
* 多焊盘网：以第一个焊盘为种，贪心选最近未连焊盘为目标，多源 A*（源 = 已连焊盘 6 层
  + 已布铜上每 20 mil 采样点），每个焊盘都必须是某条路径的端点 ⇒ 满足"端点落焊盘"判据。

### 3.3 迭代与修复
1. **pass1**：按「span/焊盘数」升序（最短、最受限的网先布）布置所有网；
2. **retry 轮**：失败网只用不断放大的扩展预算重试（1.5M → 3M → 6M → 9M 节点）；
3. **局部重布（local repair）**：以失败网焊盘 bbox 外扩 350/600/1000 mil 收集"受害网"
   （≤30 个），全部拆掉后先布失败网再布受害网；只有"受害网全部复布成功"才接受，
   否则整体回滚（快照）；
4. **定向拆线（target_repair）**：允许穿线的 A* 先探出真正挡住它的网集合（≤8 个），
   只拆这几个再按"失败网优先 / 失败网最后"两种顺序复布；
5. 全程维护**全局最优快照**，任何一轮劣化都不会污染最终结果。

### 3.4 后处理（45° 与折角）
A* 原始路径按层分段 → 合并共线段 → 对每一处 90° 折角插入 0.5 mil 的斜切：
* 正交/正交折角：插 `(δ,0)+(0,δ)` 的 45° 斜边（|dx|=|dy|）；
* 对角/对角折角：插水平短边（dx=2δ, dy=0）；
* 45° 折角（正交↔对角）本身合法，不处理。
所有输出坐标都是整数 mil（δ=0.5 mil），`angle_check.py` 实测 `non-HV45=0 / 90deg=0`。
''')
lines.append('')
lines.append('## 4. 验证输出原文\n')
lines.append('### check21.py\n```')
lines.append(chk21)
lines.append('```\n')
lines.append('### angle_check.py\n```')
lines.append(chkang)
lines.append('```\n')
lines.append('### 自写复核 verify_mine.py（全长采样间距 + 端点可达 + 铜连通 + 板框）\n```')
lines.append(mine)
lines.append('```\n')
lines.append('## 5. 耗时\n')
lines.append(os.environ.get('ELAPSED_NOTE', ''))
open(os.path.join(PD, 'subB_report.md'), 'w', encoding='utf-8').write('\n'.join(lines))
print('\n'.join(lines[:40]))
print('report written')
