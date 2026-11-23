#!/usr/bin/env python3
"""离线分析 B05-B13 诊断快照，生成结构化汇总 MD/JSON。纯离线，不触碰 EDA。"""
import os
import sys
import json
import datetime
from collections import Counter

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTDIR = os.path.join(ROOT, 'tools', 'route_b01', 'diag_dumps2')
PWR = {'GND', '+5V', '+VLED'}

BOARDS = [
    ('B05-1_POOL1', 'dac4249e06312b35'), ('B05-2_POOL1', '36b476940e3fda9d'),
    ('B06-1_CONV2', '1065a48992fe514e'), ('B06-2_CONV2', 'b4821cc3c9ac1c41'),
    ('B06-3_CONV2', '3faffcdc699b4571'), ('B06-4_CONV2', '8b2be0a7c5d0d05d'),
    ('B06-5_CONV2', '8f37d401e8303546'), ('B06-6_CONV2', '55d63dec0f1ca079'),
    ('B06-7_CONV2', 'a2e6de1206f77143'),
    ('B07-1_POOL2', 'd16eb9f60c215e55'), ('B07-2_POOL2', '000c8f570cc54920'),
    ('B08-1_FC1', '4f81754cd74e0db5'), ('B08-2_FC1', '74569a84d897032a'),
    ('B08-3_FC1', '02934d45a8fe13ce'), ('B08-4_FC1', 'bee5fd029b4385d7'),
    ('B08-5_FC1', 'ddfb9317af5b3188'), ('B08-6_FC1', '6caed05b388ce0db'),
    ('B09-1_FC2', '8a3a76f2e90b7946'), ('B09-2_FC2', '4712cbb3e3f11a83'),
    ('B09-3_FC2', '4236c1ccc276d795'), ('B09-4_FC2', '357e1e067f4cd1fb'),
    ('B09-5_FC2', 'b94e38305e494377'), ('B09-6_FC2', 'dc4f2f8110611757'),
    ('B10-1_ARGMAX', '69883b70d43d1c78'), ('B10-2_ARGMAX', 'fbb1615f3c6c77ed'),
    ('B11-1_BUSFAB', '5f343c18d39c83a3'), ('B11-2_BUSFAB', '2e26629e9e9ccc81'),
    ('B12-1_HOSTIO', '82016c92d0eb15b6'), ('B12-2_HOSTIO', '0a492c0aa955e7cc'),
    ('B12-3_HOSTIO', '19fcdf94ef2e226b'),
    ('B13_LUT_REF', 'af41eacfd0e7736e'),
]


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def is_power(net):
    return net in PWR or net.split('/')[-1] in PWR


def analyze(name, uuid):
    d = load(os.path.join(OUTDIR, name + '.json'))
    r = load(os.path.join(OUTDIR, name + '_drc.json'))
    ly = load(os.path.join(OUTDIR, name + '.layers.json'))
    s = {'name': name, 'uuid': uuid, 'collect_ok': False, 'errors': []}

    if d is None:
        s['errors'].append('dump missing/invalid')
    if r is None or 'violations' not in r:
        s['errors'].append('drc missing/invalid')
    if d is None or (r is None or 'violations' not in r):
        s['difficulty'] = 'unknown'
        s['layout_verdict'] = 'UNKNOWN'
        return s
    s['collect_ok'] = True

    # 层数
    layers = None
    if ly and isinstance(ly.get('result'), dict):
        layers = ly['result'].get('copperLayerCount')
    if layers is None:
        layers = d.get('copperLayers')
    s['copper_layers'] = layers

    # 元件与板内判定
    comps = d.get('components', [])
    bbox = (d.get('outline') or {}).get('bbox') or {}
    ymin, ymax = bbox.get('minY', 0), bbox.get('maxY', 0)
    xmin, xmax = bbox.get('minX', 0), bbox.get('maxX', 0)
    ys = [float(c['y']) for c in comps if c.get('y') is not None]
    xs = [float(c['x']) for c in comps if c.get('x') is not None]
    inb_y = sum(1 for y in ys if ymin <= y <= ymax)
    inb_x = sum(1 for x in xs if xmin <= x <= xmax)
    s['components'] = len(comps)
    s['components_in_board_y'] = inb_y
    s['components_in_board_x'] = inb_x
    s['in_board_ratio_y'] = round(inb_y / len(comps), 4) if comps else 0.0
    s['outline_bbox'] = {'minX': xmin, 'minY': ymin, 'maxX': xmax, 'maxY': ymax}
    s['component_y_range'] = [min(ys), max(ys)] if ys else None
    ratio = s['in_board_ratio_y']
    s['layout_verdict'] = 'OK' if ratio >= 0.95 else ('BAD' if ratio < 0.5 else 'PARTIAL')

    # 焊盘 / 信号网
    pads = 0
    nets = set()
    for c in comps:
        for p in c.get('pads', []):
            pads += 1
            n = p.get('net')
            if n and not is_power(n):
                nets.add(n)
    s['pads'] = pads
    s['signal_nets'] = len(nets)

    # 铜
    cu = d.get('copper') or {}
    tracks = (cu.get('lines') or 0) + (cu.get('arcs') or 0)
    s['tracks'] = tracks
    s['vias'] = cu.get('vias') or 0
    s['pours'] = cu.get('pours') or 0
    s['poured'] = cu.get('poured') or 0
    s['regions'] = cu.get('regions') or 0
    s['fills'] = cu.get('fills') or 0
    s['routed_lines'] = d.get('routedLines') or 0

    # DRC
    v = r.get('violations', [])
    rule_cnt = Counter(x.get('rule', '') for x in v)
    s['drc_total'] = r.get('total', len(v))
    s['drc_counts'] = dict(rule_cnt)
    s['clearance'] = sum(n for k, n in rule_cnt.items() if 'Clearance' in k)
    s['netlist_errors'] = sum(n for k, n in rule_cnt.items() if 'Netlist Error' in k)
    conn = [x for x in v if x.get('rule') == 'Connection Error']
    s['connection_errors_total'] = len(conn)
    cn = Counter(x.get('net', '') for x in conn)
    sig_pts = sum(n for k, n in cn.items() if not is_power(k))
    sig_nets = {k for k in cn if not is_power(k)}
    pwr_pts = sum(n for k, n in cn.items() if is_power(k))
    s['signal_unconnected_points'] = sig_pts
    s['signal_unconnected_nets'] = len(sig_nets)
    s['power_unconnected_points'] = pwr_pts
    pwr_break = Counter()
    for k, n in cn.items():
        if is_power(k):
            pwr_break[k.split('/')[-1]] += n
    s['power_unconnected_breakdown'] = dict(pwr_break)
    # 信号未连接 Top5 网
    top = sorted(((k, n) for k, n in cn.items() if not is_power(k)),
                 key=lambda kv: -kv[1])[:5]
    s['signal_unconnected_top5'] = [{'net': k, 'count': n} for k, n in top]

    # 难度（沿用 B02-B04 判据）
    if s['signal_nets'] >= 200 or pads >= 700:
        s['difficulty'] = 'hard'
    elif s['signal_nets'] >= 100 or pads >= 400:
        s['difficulty'] = 'medium'
    else:
        s['difficulty'] = 'easy'
    return s


def main():
    rows = [analyze(n, u) for n, u in BOARDS]
    ok = [r for r in rows if r['collect_ok']]
    bad = [r for r in rows if r.get('layout_verdict') == 'BAD']
    partial = [r for r in rows if r.get('layout_verdict') == 'PARTIAL']
    failed = [r for r in rows if not r['collect_ok']]
    diff = Counter(r.get('difficulty', 'unknown') for r in rows)
    summary = {
        'board_count': len(rows),
        'collect_ok': len(ok),
        'collect_failed': len(failed),
        'failed_boards': [r['name'] for r in failed],
        'layout_bad': [r['name'] for r in bad],
        'layout_partial': [r['name'] for r in partial],
        'difficulty': dict(diff),
        'total_signal_unconnected_points': sum(r.get('signal_unconnected_points', 0) for r in ok),
        'total_signal_nets': sum(r.get('signal_nets', 0) for r in ok),
        'total_clearance': sum(r.get('clearance', 0) for r in ok),
        'netlist_error_boards': [r['name'] for r in ok if r.get('netlist_errors', 0) > 0],
        'routed_boards': [r['name'] for r in ok if r.get('tracks', 0) > 0],
    }
    out = {
        'meta': {
            'title': 'B05-B13 剩余 31 块 PCB 现状诊断（只读）',
            'generated_at': datetime.datetime.now().isoformat(timespec='seconds'),
            'project': '74CNN-BRD',
            'window': 'bf2585e4-c303-4232-b98f-c1dfd9e293dd',
            'windows_used': [
                'e4db3a00-c620-44e1-b29a-5c2effb77a5d (前 9 板)',
                '119edce9-c19a-4f45-8ff0-69240b5325b3 (第 10-20 板)',
                'bf2585e4-c303-4232-b98f-c1dfd9e293dd (第 21-31 板)',
            ],
            'source': 'easyeda CLI v1.19.0 read-only: pcb layers / pcb dump --include-copper / pcb drc --json',
            'note': '未执行 save / pour / autoroute / modify / track / via / clear 等任何写操作；连接器两次断开后用 tools/eda_recover.py 恢复并重新取窗口',
        },
        'summary': summary,
        'boards': rows,
    }
    jpath = os.path.join(ROOT, 'tools', 'route_b01', 'B05_B13_DIAG.json')
    with open(jpath, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # ---- Markdown ----
    L = []
    L.append('# B05-B13 剩余 31 块 PCB 现状诊断（只读）\n')
    L.append('生成时间：%s　工程：`74CNN-BRD`　最终窗口：`%s`' %
             (out['meta']['generated_at'], out['meta']['window']))
    L.append('数据源：easyeda CLI v1.19.0 只读采集（pcb layers / pcb dump --include-copper / pcb drc --json）。')
    L.append('窗口：每阶段单一固定窗口串行采集；连接器两次断开（第 9、20 板后）后用 `tools/eda_recover.py --recover` 恢复并重新取窗口，未恢复前不继续。')
    L.append('> 诊断过程未执行 save / pour / autoroute / modify / track / via / clear 等任何写操作（恢复脚本内部 best-effort save 为连接器失效时的自恢复行为，非诊断写入）。\n')

    L.append('## 1. 逐板摘要（板名|层数|元件数|板内元件数|走线数|信号未连接点|Clearance|判定）\n')
    L.append('| 板名 | doc uuid | 层数 | 元件数 | 板内元件(y) | 走线数 | 信号未连接点 | Clearance | 判定 | 难度 |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    for r in rows:
        if not r['collect_ok']:
            L.append('| %s | `%s` | — | — | — | — | — | — | 采集失败 | unknown |' %
                     (r['name'], r['uuid']))
            continue
        L.append('| %s | `%s` | %s | %d | %d (%.0f%%) | %d | %d | %d | %s | %s |' % (
            r['name'], r['uuid'], r.get('copper_layers'), r['components'],
            r['components_in_board_y'], 100 * r['in_board_ratio_y'],
            r['tracks'], r['signal_unconnected_points'], r['clearance'],
            r['layout_verdict'], r['difficulty']))
    L.append('')

    L.append('## 2. 铜与连接细节\n')
    L.append('| 板名 | 焊盘 | 信号网数 | tracks/vias/pours/poured | Connection总数 | 信号未连接(点/网) | 电源未连接 | Netlist Error |')
    L.append('|---|---|---|---|---|---|---|---|')
    for r in rows:
        if not r['collect_ok']:
            continue
        L.append('| %s | %d | %d | %d/%d/%d/%d | %d | %d (%d) | %d | %d |' % (
            r['name'], r['pads'], r['signal_nets'], r['tracks'], r['vias'],
            r['pours'], r['poured'], r['connection_errors_total'],
            r['signal_unconnected_points'], r['signal_unconnected_nets'],
            r['power_unconnected_points'], r.get('netlist_errors', 0)))
    L.append('')

    L.append('## 3. 板框 bbox 与元件 y 范围（mil）\n')
    L.append('| 板名 | outline minY | outline maxY | 元件 y 范围 |')
    L.append('|---|---|---|---|')
    for r in rows:
        if not r['collect_ok']:
            continue
        bb, yr = r['outline_bbox'], r['component_y_range']
        L.append('| %s | %.1f | %.1f | %s |' % (
            r['name'], bb['minY'], bb['maxY'],
            '[%.1f, %.1f]' % (yr[0], yr[1]) if yr else '—'))
    L.append('')

    L.append('## 4. 布局异常板（需主控决策）\n')
    if bad:
        L.append('**布局坏（元件大量在板外）：** ' + ', '.join(
            '%s (%d/%d 在板内, %.0f%%)' % (
                r['name'], r['components_in_board_y'], r['components'],
                100 * r['in_board_ratio_y']) for r in bad) + '\n')
    else:
        L.append('无（全部 31 块板元件 y 均落在板框内）。\n')
    if partial:
        L.append('**部分越界（需人工复核）：** ' + ', '.join(r['name'] for r in partial) + '\n')

    L.append('## 5. 难度分级与结论\n')
    L.append('- 采集板数：%d；成功 %d，失败 %d%s。' % (
        len(rows), len(ok), len(failed),
        '（%s）' % ', '.join(summary['failed_boards']) if failed else ''))
    L.append('- 难度分布：%s。' % ', '.join('%s=%d' % (k, v) for k, v in sorted(diff.items())))
    L.append('- 已有走线板：%s。' % (', '.join(summary['routed_boards']) or '无（已采集板均零走线）'))
    if summary['netlist_error_boards']:
        L.append('- **Netlist Error（PCB 与原理图网表不匹配）：%s**（各 1 条，Import Changes），布线前建议主控复核。' %
                 ', '.join(summary['netlist_error_boards']))
    L.append('- 信号网未连接点合计：%d；信号网合计：%d；Clearance 合计：%d。' % (
        summary['total_signal_unconnected_points'], summary['total_signal_nets'],
        summary['total_clearance']))
    L.append('- 分级依据（沿用 B02-B04）：hard = 信号网≥200 或焊盘≥700；medium = 信号网100-199 或焊盘400-699；easy = 信号网<100 且焊盘<400。')
    L.append('\n原始快照与命令输出：`tools/route_b01/diag_dumps2/`（`<板名>.json`=dump，`<板名>_drc.json`=DRC，`<板名>.layers.json`=层信息）。\n')

    mpath = os.path.join(ROOT, 'tools', 'route_b01', 'B05_B13_DIAG.md')
    with open(mpath, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L))

    # 精简 stdout（每板一行）
    print('=== B05-B13 DIAG (31 boards) ===')
    for r in rows:
        if r['collect_ok']:
            print('%s|%s|%d|%d|%d|%d|%d|%s|%s' % (
                r['name'], r.get('copper_layers'), r['components'],
                r['components_in_board_y'], r['tracks'],
                r['signal_unconnected_points'], r['clearance'],
                r['layout_verdict'], r['difficulty']))
        else:
            print('%s|FAIL|%s' % (r['name'], ';'.join(r['errors'])))
    print('SUMMARY', json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
