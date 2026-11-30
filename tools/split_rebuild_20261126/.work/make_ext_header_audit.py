import json, os, re
root = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126'
AUTH = os.path.join(root, '.work', 'auth')
sp = json.load(open(os.path.join(AUTH, 'split_projects.json'), encoding='utf-8'))
out = []
groups = {}
for g in sorted(sp):
    if not re.match(r'B(0[5-9]|1[0-3])A_', g):
        continue
    build = json.load(open(os.path.join(AUTH, g + '_build.json'), encoding='utf-8'))
    gset = set()
    for b in build['boards']:
        for e in (b.get('ext_conns') or []):
            ref = e['ref']
            pins = {}
            for nm, ps in b['nets'].items():
                for r, pin in ps:
                    if r == ref:
                        pins[str(pin)] = nm
            sig = sorted(n for n in pins.values() if n not in ('GND', '+5V', '+VLED'))
            gset |= set(sig)
            lay = json.load(open(os.path.join(AUTH, '%s_pcb_b%d.json' % (g, b['board'])), encoding='utf-8'))
            present = any(q['ref'] == ref for q in lay['parts'])
            cm = json.load(open(os.path.join(AUTH, '%s_connmap_b%d.json' % (g, b['board'])), encoding='utf-8')) if os.path.exists(os.path.join(AUTH, '%s_connmap_b%d.json' % (g, b['board']))) else None
            free = {}
            if cm:
                for side in ('up', 'dn'):
                    vals = []
                    for c in (('J1', 'J2') if side == 'up' else ('J3', 'J4')):
                        vals += list(cm[side][c].values())
                    ss = [v for v in vals if v not in ('GND', '+5V', '+VLED')]
                    free[side] = [sum(1 for v in ss if v.startswith('SPARE_')), len(ss)]
            out.append({'group': g, 'board': b['board'], 'board_name': '%s-%d_%s' % (g.split('_')[0], b['board'], g.split('_', 1)[1]),
                        'ref': ref, 'fp': e['fp'], 'npin': e['npin'], 'lib': '0819f05c4eef4c71ace90d822a990e87',
                        'device': '3e4ee5c25edc40398db21a166f54374a', 'pins': pins,
                        'n_signal': len(sig), 'present_in_pcb_layout': present, 'free_edges': free})
    groups[g] = {'n_headers': sum(1 for x in out if x['group'] == g), 'union_signals': len(gset)}
json.dump({'groups': groups, 'headers': out}, open(os.path.join(AUTH, 'ext_headers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

lines = []
lines.append('# B05~B13 外部 2x32 排针审计（2026-11-30）\n')
lines.append('结论：**29 个 2x32 排针全部缺失**，不是只漏一个。当前 52 块板的 `pcb_bN.json` 里没有任何 `ext_conns` 器件；`pcb list` 的器件数 = `parts` + 4 个 30p 连接器，不含这些排针。\n')
lines.append('来源：`.work/auth/<组>_build.json` 的 `ext_conns`。它们对应每个原始源板模块的对外接口，拆分时只记录了，没有进入原理图渲染和 PCB 落地。\n')
lines.append('| 组 | 板 | 排针 | 封装 | 信号脚 | 当前PCB | 上边空闲(SPARE/信号) | 下边空闲 |')
lines.append('|---|---:|---|---|---:|---|---|---|')
for x in out:
    fe = x['free_edges'] or {}
    up = '%s/%s' % tuple(fe.get('up', ['?', '?'])) if fe.get('up') else '?'
    dn = '%s/%s' % tuple(fe.get('dn', ['?', '?'])) if fe.get('dn') else '?'
    lines.append('| %s | %d | %s | %s | %d | %s | %s | %s |' % (
        x['group'], x['board'], x['ref'], x['fp'], x['n_signal'],
        '有' if x['present_in_pcb_layout'] else '**无**', up, dn))
lines.append('\n## 组级并集\n')
lines.append('| 组 | 排针数 | 外联网并集（信号） | 单 64p 是否够 |')
lines.append('|---|---:|---:|---|')
for g, v in groups.items():
    lines.append('| %s | %d | %d | %s |' % (g, v['n_headers'], v['union_signals'], '够' if v['union_signals'] <= 64 else '**不够**'))
lines.append('\n> B05/B07 的 2 个针脚位不同（J20401 42 信号 / J20402 45 信号，并集 60）；B06 并集 180、B08 147、B09 162、B12 110。**不能把每组压成一个 64p 排针**，否则会删外联网、破坏 A4。B6 的“一模块一针”应按“一个原始源板模块”理解。\n')
lines.append('\n## 物理约束\n')
lines.append('- 2x32/2.54 封装实测 **3100 x 205 mil**（32 列 x 2 排）；板框 3937 x 3228 mil。')
lines.append('- 现有 30p 连接器带：x 465..3471，上带 y 39.8..430.2，下带 y 2797.8..3188.2。中间板没有 205 mil 高的全宽空带；直接加会压 30p 焊盘。')
lines.append('- 组端板有完全空闲的边：B05-1 上边 100/100 SPARE、B05-4 下边 100/100 SPARE；这类板可用 2x32 替换该端未用的 30p 对。')
lines.append('- 内板必须重排并预留左侧 215 mil 走廊（或等效空地），不能硬叠。')
open(os.path.join(root, 'docs', 'EXT_HEADER_AUDIT.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
print('headers', len(out), 'groups', groups)
print('wrote docs/EXT_HEADER_AUDIT.md and .work/auth/ext_headers.json')
