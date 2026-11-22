import json, os, collections, datetime

BASE = 'tools/route_b01'
DUMP = BASE + '/diag_dumps'
BOARDS = [
    ('B02_TIMING', 'a8a7bb9eb952a5f7'),
    ('B03-1_MEMORY', 'd760df1fa8af5bfc'),
    ('B03-2_MEMORY', '7f08bbdec72478d8'),
    ('B03-3_MEMORY', '7ce97899ea288f46'),
    ('B03-4_MEMORY', '822ec5745398cfb8'),
    ('B03-5_MEMORY', '42f9160329b94bb4'),
    ('B03-6_MEMORY', 'e4b2cb67c3463844'),
    ('B03-7_MEMORY', '046a237b7518687e'),
    ('B03-8_MEMORY', 'c03b63553aa7180b'),
    ('B04-1_CONV1', '57b3a17d097a9dc8'),
    ('B04-2_CONV1', '1595c28f09776867'),
    ('B04-3_CONV1', '63e51bbf27830514'),
    ('B04-4_CONV1', '927fcbdb96452313'),
    ('B04-5_CONV1', '4f27caeb9456f979'),
    ('B04-6_CONV1', '8895b32d49c2124b'),
]
POWER_TOKENS = ('GND', '+5V', '+VLED')
FAIL_REASON = ('B04-1 完成 DRC 后 EDA 连接器断开（health: windows=[]）；B04-2 doc open 报 '
               'connector disconnected before responding，其后所有 open/layers/dump/drc 均报 '
               'no connected window。只读约束下不得执行 web reload（含 save）或 doc reload（含 save），'
               '故未恢复连接；如实记录失败。')


def is_power(net):
    return any(t in str(net).upper() for t in POWER_TOKENS)


def load_json(p):
    with open(p, encoding='utf-8', errors='replace') as f:
        return json.load(f)


def load_drc(p):
    s = open(p, encoding='utf-8', errors='replace').read().lstrip()
    d, _ = json.JSONDecoder().raw_decode(s)
    return d


rows = []
for name, uuid in BOARDS:
    dp = f'{DUMP}/{name}.json'
    lp = f'{DUMP}/{name}.layers.json'
    rp = f'{DUMP}/{name}.drc.json'
    row = {
        'board': name, 'doc_uuid': uuid, 'status': 'failed', 'error': None,
        'copper_layer_count': None, 'enabled_copper_layer_ids': [],
        'components': None, 'pads': None, 'tracks': None, 'vias': None, 'pours': None,
        'drc_passed': None, 'drc_total': None, 'connection_errors': None, 'clearance_errors': None,
        'connection_error_power_nets': {}, 'connection_error_signal_nets': {},
        'connection_error_signal_top10': [], 'signal_nets_total': None, 'power_nets_total': None,
        'signal_nets_covered_by_tracks': [], 'signal_nets_covered_count': 0,
        'track_signal_coverage_pct': None, 'bbox': None,
        'difficulty': 'unknown', 'difficulty_reason': '',
    }
    if not os.path.isfile(dp):
        row['error'] = FAIL_REASON
        rows.append(row)
        continue
    try:
        d = load_json(dp)
        l = load_json(lp) if os.path.isfile(lp) else None
        dr = load_drc(rp) if os.path.isfile(rp) else None
    except Exception as e:
        row['error'] = '解析失败: ' + str(e)
        rows.append(row)
        continue
    row['status'] = 'ok'
    row['capture_document_uuid'] = d.get('capture', {}).get('documentUuid')
    row['identity_verified'] = d.get('capture', {}).get('identityVerified')
    row['copper_layer_count'] = d.get('copperLayers')
    if l and l.get('ok'):
        row['enabled_copper_layer_ids'] = [x['id'] for x in l['result']['layers']
                                           if x.get('type') == 'SIGNAL' and x.get('layerStatus') == 1]
    else:
        row['enabled_copper_layer_ids'] = [1, 2] if d.get('copperLayers') == 2 else []
    comps = d.get('components', [])
    row['components'] = len(comps)
    row['pads'] = sum(len(c.get('pads', [])) for c in comps)
    cu = d.get('copper', {})
    lines = cu.get('lines', [])
    row['tracks'] = len(lines)
    row['vias'] = len(cu.get('vias', []))
    row['pours'] = len(cu.get('pours', []))
    row['bbox'] = d.get('outline', {}).get('bbox')
    padnets = set()
    for c in comps:
        for p in c.get('pads', []):
            if p.get('net'):
                padnets.add(p['net'])
    sig = {n for n in padnets if not is_power(n)}
    row['signal_nets_total'] = len(sig)
    row['power_nets_total'] = len(padnets) - len(sig)
    covered = sorted({x.get('net') for x in lines if x.get('net') and not is_power(x['net'])})
    row['signal_nets_covered_by_tracks'] = covered
    row['signal_nets_covered_count'] = len(covered)
    row['track_signal_coverage_pct'] = round(100 * len(covered) / len(sig), 1) if sig else 0
    if dr:
        row['drc_passed'] = dr.get('passed')
        row['drc_total'] = dr.get('total')
        c = dr.get('counts', {})
        row['connection_errors'] = c.get('Connection Error', 0)
        row['clearance_errors'] = c.get('Clearance Error', 0)
        ce = [v for v in dr.get('violations', []) if v.get('rule') == 'Connection Error']
        by = collections.Counter(v.get('net', '?') for v in ce)
        row['connection_error_power_nets'] = dict(sorted(
            ((n, k) for n, k in by.items() if is_power(n)), key=lambda x: -x[1]))
        sigby = collections.Counter(v.get('net', '?') for v in ce if not is_power(v.get('net', '?')))
        row['connection_error_signal_nets'] = dict(sorted(sigby.items(), key=lambda x: (-x[1], x[0])))
        row['connection_error_signal_top10'] = [
            {'net': n, 'count': k} for n, k in sorted(sigby.items(), key=lambda x: (-x[1], x[0]))[:10]]
    sn = row['signal_nets_total'] or 0
    pads = row['pads'] or 0
    layers = row['copper_layer_count'] or 0
    if layers >= 4:
        if sn >= 200 or pads >= 700:
            g, r = 'hard', '信号网/焊盘规模大'
        elif sn >= 100 or pads >= 400:
            g, r = 'medium', '4+ 层可用，规模中等'
        else:
            g, r = 'easy', '4+ 层且规模较小'
    else:
        if sn >= 200 or pads >= 700:
            g, r = 'hard', f'仅 {layers} 层且信号网 {sn} / 焊盘 {pads} 规模大'
        elif sn >= 100 or pads >= 400:
            g, r = 'medium', f'仅 {layers} 层，信号网 {sn} / 焊盘 {pads}，且零走线'
        else:
            g, r = 'easy', f'{layers} 层且规模较小'
    row['difficulty'] = g
    row['difficulty_reason'] = r
    rows.append(row)

ok = [r for r in rows if r['status'] == 'ok']
bad = [r for r in rows if r['status'] == 'failed']
global_stats = {
    'boards_total': len(rows), 'boards_collected': len(ok), 'boards_failed': len(bad),
    'failed_boards': [r['board'] for r in bad],
    'failure_reason': FAIL_REASON,
    'boards_with_tracks': [r['board'] for r in ok if (r['tracks'] or 0) > 0],
    'zero_track_boards': [r['board'] for r in ok if (r['tracks'] or 0) == 0],
    'copper_layer_distribution': dict(collections.Counter(str(r['copper_layer_count']) for r in ok)),
    'total_signal_nets_collected': sum(r['signal_nets_total'] or 0 for r in ok),
    'total_connection_errors_collected': sum(r['connection_errors'] or 0 for r in ok),
    'total_signal_connection_errors_collected': sum(sum(r['connection_error_signal_nets'].values()) for r in ok),
    'total_power_connection_errors_collected': sum(sum(r['connection_error_power_nets'].values()) for r in ok),
    'difficulty_distribution': dict(collections.Counter(r['difficulty'] for r in rows)),
    'note': 'B01 最终为 6 层（Top1/Bottom2/Inner1=15/Inner2=16/Inner3=17/Inner4=18）；本次采集的 B02-B04 板均为 2 层且零走线。',
}
out = {
    'generated_at': datetime.datetime.now().isoformat(timespec='seconds'),
    'project': '74CNN-BRD',
    'source': 'easyeda CLI v1.19.0 (read-only: doc open / pcb layers / pcb dump --include-copper / pcb drc --json)',
    'boards': rows, 'global_stats': global_stats,
}
with open(f'{BASE}/B02_B04_DIAG.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

L = []
L.append('# B02-B04 组 15 块 PCB 现状诊断（只读）\n')
L.append(f"生成时间：{out['generated_at']}　工程：`74CNN-BRD`　数据源：easyeda CLI v1.19.0 只读采集（doc open / pcb layers / pcb dump --include-copper / pcb drc --json）。\n")
L.append('> 全程未执行 save / pour / autoroute / modify / track / via / clear / rip-up 等任何写操作；未改动固定对象。\n')
L.append('## 1. 汇总表\n')
L.append('| 板名 | doc uuid | 层数(启用铜层id) | 元件/焊盘 | tracks/vias/pours | DRC Connection / Clearance | 信号网数 | 信号网未连接数(网数) | 信号网走线覆盖 | 难度 |')
L.append('|---|---|---|---|---|---|---|---|---|---|')
for r in rows:
    if r['status'] != 'ok':
        L.append(f"| {r['board']} | `{r['doc_uuid']}` | — | — | — | — | — | — | — | unknown（采集失败） |")
        continue
    ce = f"{r['connection_errors']} / {r['clearance_errors']}"
    sc = sum(r['connection_error_signal_nets'].values())
    L.append(f"| {r['board']} | `{r['doc_uuid']}` | {r['copper_layer_count']} ({','.join(map(str, r['enabled_copper_layer_ids']))}) | {r['components']}/{r['pads']} | {r['tracks']}/{r['vias']}/{r['pours']} | {ce} | {r['signal_nets_total']} | {sc} ({len(r['connection_error_signal_nets'])}) | {r['signal_nets_covered_count']} ({r['track_signal_coverage_pct']}%) | {r['difficulty']} |")
L.append('')
L.append('## 2. Connection Error 按网统计（电源网 vs 信号网）\n')
L.append('| 板名 | 电源网未连接 (GND/+5V/+VLED) | 信号网未连接合计 | 信号网未连接网数 |')
L.append('|---|---|---|---|')
for r in rows:
    if r['status'] != 'ok':
        L.append(f"| {r['board']} | — | — | — |")
        continue
    p = r['connection_error_power_nets']
    ps = ', '.join(f'{k}={v}' for k, v in p.items()) or '—'
    L.append(f"| {r['board']} | {ps}（合计 {sum(p.values())}） | {sum(r['connection_error_signal_nets'].values())} | {len(r['connection_error_signal_nets'])} |")
L.append('')
L.append('### 信号网未连接数 Top 10（每板）\n')
for r in rows:
    if r['status'] != 'ok':
        L.append(f"**{r['board']}**：采集失败，无数据。\n")
        continue
    top = r['connection_error_signal_top10']
    L.append(f"**{r['board']}**：" + ('；'.join(f"`{x['net']}`={x['count']}" for x in top) if top else '无信号网未连接') + '。\n')
L.append('## 3. 板框 bbox（mil，dump 为 AABB 近似）\n')
L.append('| 板名 | minX | minY | maxX | maxY |')
L.append('|---|---|---|---|---|')
for r in rows:
    if r['status'] != 'ok' or not r['bbox']:
        L.append(f"| {r['board']} | — | — | — | — |")
        continue
    b = r['bbox']
    L.append(f"| {r['board']} | {b['minX']} | {b['minY']} | {b['maxX']} | {b['maxY']} |")
L.append('')
L.append('## 4. 全局统计与结论\n')
g = global_stats
L.append(f"- 板数：{g['boards_total']}；成功采集 {g['boards_collected']}，失败 {g['boards_failed']}（{', '.join(g['failed_boards'])}）。")
L.append(f"- 层数：成功采集的 {g['boards_collected']} 块**全部为 2 层**（启用铜层 id 1=Top、2=Bottom），无 4/6 层；B01 为对照的 6 层板。")
L.append(f"- 已有走线板：**{('、'.join(g['boards_with_tracks']) if g['boards_with_tracks'] else '无')}**；零走线板：{', '.join(g['zero_track_boards'])}（tracks=vias=pours=0，需从零布线）。")
L.append(f"- 采集板信号网合计 {g['total_signal_nets_collected']}；Connection Error 合计 {g['total_connection_errors_collected']}（电源网 {g['total_power_connection_errors_collected']}、信号网 {g['total_signal_connection_errors_collected']}）。")
L.append(f"- 难度分布：{', '.join(f'{k}={v}' for k, v in g['difficulty_distribution'].items())}。")
L.append('')
L.append('### 布线难度分级依据\n')
L.append('- `hard`：信号网 >= 200 或焊盘 >= 700，且仅 2 层可用；本组仅 B04-1_CONV1（258 信号网 / 788 焊盘 / 769 Connection Error）。')
L.append('- `medium`：信号网 100-199 或焊盘 400-699，且仅 2 层、零走线；B02_TIMING 与 B03-1..8 全部落入此档。')
L.append('- `easy`：信号网 < 100 且焊盘 < 400（本组无）；若升级到 4+ 层可显著降级。')
L.append('- 失败板（B04-2..6）无法分级，记为 `unknown`；其网表规模推测与 B04-1 同族，建议恢复连接后按 hard/medium 复核。')
L.append('')
L.append('### 失败原因与恢复条件\n')
L.append(g['failure_reason'])
L.append('')
L.append('原始快照与命令输出见 `tools/route_b01/diag_dumps/`（`<板名>.json` = dump，`<板名>.layers.json` = 层信息，`<板名>.drc.json` = DRC）。\n')
with open(f'{BASE}/B02_B04_DIAG.md', 'w', encoding='utf-8') as f:
    f.write('\n'.join(L))
print('WROTE', f'{BASE}/B02_B04_DIAG.json', f'{BASE}/B02_B04_DIAG.md')
print('rows', len(rows), 'ok', len(ok), 'failed', len(bad))
