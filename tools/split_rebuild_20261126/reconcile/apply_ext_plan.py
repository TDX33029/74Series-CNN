#!/usr/bin/env python3
"""B05~B13 外部 2x32 排针 + 端板单面连接器：全批离线落地。

规则（用户 2026-11-30 明确）：
- 每组最顶层板（板1）只保留下方 J3/J4；最底层板（末板）只保留上方 J1/J2；
- 顶层板若本身有外部排针 -> 排针贴顶边横放；
- 底层板若本身有外部排针 -> 排针贴底边横放；
- 中间板的外部排针 -> 左走廊竖放（先重排 IC 左界到 215mil）；
- 单板组 B13 无外部排针，保留 4 个 30p。
"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); AUTH = os.path.join(ROOT, '.work', 'auth')
PY = sys.executable


def load(p):
    with open(p, encoding='utf-8') as f: return json.load(f)


def run(args):
    r = subprocess.run([PY, '-I', '-u'] + args, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        print('CMD FAIL rc=%d: %s' % (r.returncode, ' '.join(args)))
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
    return r.returncode


def main():
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    exts = load(os.path.join(AUTH, 'ext_headers.json'))['headers']
    by_board = {(e['group'], int(e['board'])): e for e in exts}
    groups = [g for g in sp if g.upper().startswith(('B05', 'B06', 'B07', 'B08',
                                                     'B09', 'B10', 'B11', 'B12', 'B13'))]
    summary = []
    for g in groups:
        names = list(sp[g]['boards'].keys())
        n = len(names)
        for b in range(1, n + 1):
            ext = by_board.get((g, b))
            first, last = (b == 1), (b == n)
            # B13 单板：上下都连着，不能删任何一侧
            if n == 1:
                edge = None
            elif ext:
                # 用户 2026-11-30 追加：2x32 一律竖放在最左侧，
                # 绝不能占用/干扰上下两条 30p×2 板间连接器带。
                edge = 'left'
            else:
                edge = None

            if edge == 'left':
                # 先重排，预留左侧 215mil 给排针
                run([os.path.join(HERE, 'pcb_layout_ext.py'), '--group', g,
                     '--board', str(b)])
            if edge:
                run([os.path.join(HERE, 'add_ext_header_layout.py'), '--group', g,
                     '--board', str(b), '--edge', edge])
            elif ext and n == 1:
                # 单板组若有排针，理论上不删连接器，放左走廊
                run([os.path.join(HERE, 'add_ext_header_layout.py'), '--group', g,
                     '--board', str(b), '--edge', 'left'])
            if n == 1:
                # 单板组：上下都要连，保留 4 个 30p
                pass
            elif first or last:
                # 端板单面：顶板删 J1/J2，底板删 J3/J4（与排针位置无关）
                path = os.path.join(AUTH, '%s_pcb_b%d.json' % (g, b))
                lay = load(path)
                for k in (('J1', 'J2') if first else ('J3', 'J4')):
                    lay.get('conns', {}).pop(k, None)
                with open(path, 'w', encoding='utf-8', newline='\n') as f:
                    json.dump(lay, f, ensure_ascii=False, indent=1)

            # 加针/删连接器后修驱动件精确 y（避免压排针或连接器）
            run([os.path.join(HERE, 'fix_v7_exact_y.py'), '--group', g, '--board', str(b)])
            summary.append((g, b, edge or ('end-no-header' if (first or last) else 'keep'),
                            ext['ref'] if ext else '-', len(load(os.path.join(
                                AUTH, '%s_pcb_b%d.json' % (g, b))).get('conns', {}))))
    print('%-12s %3s %-15s %-8s conns' % ('group', 'b', 'edge', 'ext'))
    for x in summary:
        print('%-12s %3d %-15s %-8s %s' % x)
    return 0


if __name__ == '__main__':
    sys.exit(main())
