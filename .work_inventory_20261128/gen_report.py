import json, os, re, collections

BASE = 'D:/Document/tempPrj/74Series-CNN'
REP = BASE + '/tools/split_rebuild_20261126/reports'
inv_path = REP + '/BOARD_INVENTORY_20261128.json'
d = json.load(open(inv_path, encoding='utf-8'))
rows = d['boards']

# Mutually exclusive classification: move flagged boards into D.
for r in rows:
    if r['flags']:
        r['class'] = 'D'
d['classification'] = {
    'A_original': sum(1 for r in rows if r['class'] == 'A'),
    'B_split_suffix': sum(1 for r in rows if r['class'] == 'B'),
    'C_special_naming': sum(1 for r in rows if r['class'] == 'C'),
    'D_suspicious': sum(1 for r in rows if r['class'] == 'D'),
}
json.dump(d, open(inv_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

L = []
L.append('# 74CNN-BRD 板卡资产盘点（2026-11-28）\n\n')
L.append('本报告为只读盘点。数据来源：本次实测 EDA `sch pages --project 74CNN-BRD`（.work_inventory_20261128/pages.json，185 页）、.work_20261128/boards.json（93 块板）；器件数来自离线网表快照（来源见第 2 节脚注）。本次查询期间 EDA 连接器 `windows=0`，因此没有新增 EDA 写入或新导出。\n\n')
L.append('## 1. 分类统计\n\n')
L.append('| 分类 | 数量 | 说明 |\n|---|---|---|\n')
L.append('| A 原设计板 | 46 | 47 个原始名字中 46 个仍在工程内；B04-2_CONV1 已被拆分成 B04-2A/B04-2B |\n')
L.append('| B 拆分板（数字后缀） | 42 | _1/_2/_3/_4/_6；无 _5 |\n')
L.append('| C 特殊命名 | 3 | B04-2A_CONV1、B04-2B_CONV1、B10-1A_ARGMAX |\n')
L.append('| D 可疑/废弃 | 2 | B10-1_ARGMAX_1（无 PCB）、B10-2_ARGMAX_2（无快照且 EDA 不可读） |\n\n')
L.append('页面总数 185：88 块板 2 页，2 块板 3 页，3 块板 1 页。器件数为网表组件数，不是页面 sch list 计数（别名会造成差异）。\n\n')
L.append('## 2. 93 块板完整清单\n\n')
L.append('器件数来源简写：SIM93=.work_20261128/sim_boards_93/<名>.txt；SIM47=Simulation/eda_export/boards/<名>.txt；ENET=.work_20261128/enets 或 enets2/<名>.enet；ART=.easyeda/artifacts/*.enet。单引脚网数与器件数取自同一快照（sim 为全部网表单引脚网，enet 为具名单引脚网）。\n\n')
L.append('| 板名 | schematicUuid | 页面数 | 器件数 | 有PCB? | 分类 | 单引脚网 | 来源 |\n|---|---|---:|---:|:---:|:---:|---:|---|\n')
for r in rows:
    src = (r.get('source_file') or '').replace('\\', '/')
    if 'sim_boards_93' in src: tag = 'SIM93'
    elif 'Simulation/eda_export/boards' in src: tag = 'SIM47'
    elif '/enets/' in src or '/enets2/' in src: tag = 'ENET'
    elif '/artifacts/' in src: tag = 'ART'
    else: tag = '-'
    sp = r.get('single_pin_nets')
    sp = sp if sp is not None else '-'
    dev = r['stats']['devices'] if r['stats'] else '-'
    L.append('| %s | %s | %d | %s | %s | %s | %s | %s |\n' % (
        r['name'], r['schematicUuid'], r['pages'], dev,
        'Y' if r['pcbUuid'] else 'N', r['class'], sp, tag))
L.append('\n## 3. 重复/废弃板清单\n\n')
L.append('功能基名相同的板组（基名 = 去掉末尾 _数字）：\n\n')
g = collections.defaultdict(list)
for r in rows:
    g[re.sub(r'_\d+$', '', r['name'])].append(r['name'])
for k, v in sorted(g.items()):
    if len(v) > 1:
        L.append('- %s: %s\n' % (k, ', '.join(sorted(v))))
L.append('\n明确异常：\n\n')
L.append('- B06-4A_CONV2 与 B06-4B_CONV2 共用 schematicUuid e3b30fc954d849e0 与同一对页面（fd70848dab0495b1、13513337438e8d77）。两份不同内容（A: 67 器件含 J_B064A；B: 43 器件含 J20504/J_B064B，来自 STATUS_20261128.md）只保留了一份文档，不能直接删除任一块。\n')
L.append('- B09-2A_FC2 与 B09-2B_FC2 共用 schematicUuid a9962ccf0f6e131e 与同一对页面（bb98cf33a8b114fa、e98a70edc720328a）。两份不同内容（A: 67 器件含 J_B092A；B: 44 器件含 J20802/J_B092B）只保留了一份文档。\n')
L.append('- 原始 B04-2_CONV1 已不在工程内，被 C 类 B04-2A_CONV1/B04-2B_CONV1 取代。\n')
L.append('- B10-1_ARGMAX_1 无 PCB 文档；B10-2_ARGMAX_2 没有任何离线快照，本次 EDA 连接器不可用，无法读取。\n\n')
L.append('## 4. 残留线段（悬空桩线）问题清单\n\n')
L.append('判据：网表快照中的具名单引脚网（ename 中仅连 1 个 pin 的具名网）与 UNCONNECTED-* 网。具名单引脚网并不 100% 是残留线段——部分属于设计上悬空的芯片输出（例如 UNCONNECTED-(Uxxxx-S4-PAD10)）——但数量异常高时应优先排查。当天 .enet 快照比 sim 网表更接近页面现状。\n\n')
L.append('### 4.1 当前 .enet 快照（具名单引脚网，按数量排序）\n\n')
L.append('| 板(plan) | 总网数 | 全部单引脚网 | 具名单引脚网 | 样例 |\n|---|---:|---:|---:|---|\n')
enet = json.load(open(BASE + '/.work_inventory_20261128/enet_single_stats.json', encoding='utf-8'))
for n, v in sorted(enet.items(), key=lambda x: -x[1][2])[:22]:
    sample = '; '.join(p[0] for p in v[3][:3]).replace('|', '\\|')
    L.append('| %s | %d | %d | %d | %s |\n' % (n, v[0], v[1], v[2], sample))
L.append('\n### 4.2 原始/仿真网表快照（含匿名网，按数量排序）\n\n')
L.append('| 板 | 总网数 | 单引脚网 | 样例 |\n|---|---:|---:|---|\n')
sing = json.load(open(BASE + '/.work_inventory_20261128/single_pin_stats.json', encoding='utf-8'))
for n, v in sorted(sing.items(), key=lambda x: -x[1]['n_single'])[:16]:
    sample = '; '.join(p[0] for p in v['sample'][:3]).replace('|', '\\|')
    L.append('| %s | %d | %d | %s |\n' % (n, v['total_nets'], v['n_single'], sample))
L.append('\n### 4.3 已知修复过的板（对照）\n\n')
L.append('B04-2C/B04-2D/B06-1A/B06-1B 在 sim 网表中单引脚网分别为 19/34/2/9；.enet 具名单引脚网分别为 36/60/8/48。B06-1A 最干净；B04-2D 与 B06-1B 仍有较多具名单引脚网，建议优先检查。\n\n')
L.append('### 4.4 被动器件独占具名网（更强的残留候选）\n\n')
L.append('具名网仅连 1 个 R/Q/LED 引脚时更像芯片被删后留下的桩线：B09-4B_FC2=11、B04-2B=10、B08-2A_FC1=10、B08-5B_FC1=6、B06-5B_CONV2=5、B06-7B_CONV2=4。来源：.work_20261128/enets/*.enet 的 pinInfoMap。\n\n')
L.append('## 5. 建议\n\n')
L.append('1. 保留 A 类 46 块与 C 类 3 块；C 类虽命名特殊，但属于拆分实现，不能按命名异常删除。\n')
L.append('2. B 类拆分板原则上保留；B06-4_CONV2_1 与 B09-2_FC2_1 分别承载两份不同内容，需先补齐缺失文档（B06-4B、B09-2B）再决定旧拷贝的取舍，不应直接删除。\n')
L.append('3. D 类需人工确认：B10-1_ARGMAX_1（无 PCB）、B10-2_ARGMAX_2（无快照、EDA 不可读）。\n')
L.append('4. 残留线段清理优先级（按具名单引脚网数量）：B06-3B_CONV2(66)、B08-5A_FC1(65)、B08-1B_FC1(62)、B04-2D(60)、B04-2A(57)；其次 B08-2A_FC1(55)、B08-5B_FC1(51)、B09-4B_FC2(50)、B06-1B_CONV2(48)、B09-4A_FC2(48)、B09-1A_FC2(47)。\n')
L.append('5. 用户描述的残留线段是“芯片删除后原扇出桩线+网络标签”。删除前必须用 easyeda sch list --include-pins 或 .enet 逐脚确认该网没有真实器件引脚需要它；单引脚网本身不足以证明是残留，本盘点只给出待排查清单，未作任何删除。\n\n')
L.append('## 6. 数据来源文件\n\n')
L.append('- D:/Document/tempPrj/74Series-CNN/.work_inventory_20261128/pages.json：本次 easyeda sch pages 实测。\n')
L.append('- D:/Document/tempPrj/74Series-CNN/.work_20261128/boards.json：93 块板名称、schematicUuid、PCB 映射。\n')
L.append('- D:/Document/tempPrj/74Series-CNN/.work_20261128/board_pages.json：拆分计划名到 EDA 板名/页面映射。\n')
L.append('- D:/Document/tempPrj/74Series-CNN/.work_20261128/sim_boards_93/、D:/Document/tempPrj/74Series-CNN/Simulation/eda_export/boards/：原设计与拆分网表快照。\n')
L.append('- D:/Document/tempPrj/74Series-CNN/.work_20261128/enets/、enets2/、D:/Document/tempPrj/74Series-CNN/.easyeda/artifacts/：当天网表导出快照。\n')
L.append('- 机器可读数据：D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126/reports/BOARD_INVENTORY_20261128.json\n')

open(REP + '/BOARD_INVENTORY_20261128.md', 'w', encoding='utf-8').write(''.join(L))
print('wrote', REP + '/BOARD_INVENTORY_20261128.md', os.path.getsize(REP + '/BOARD_INVENTORY_20261128.md'))
print('classification', d['classification'])
