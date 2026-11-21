#!/usr/bin/env python3
"""B03 组阶段1导出驱动：health -> openProject+openDocument+uuid校验 -> 导出 -> 网表 -> 固定对象基线 -> 坐标系探测。
只读导出，不修改任何坐标。异常重试: 等30秒 x3；仍失败即停止并汇报。
"""
import sys, os, json, time, shutil, glob, subprocess, datetime

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 工程根
TOOLS = os.path.join(BASE, 'tools')
sys.path.insert(0, TOOLS)
from bridge_run import run  # noqa: E402

BATCH = os.path.join(TOOLS, 'B03_batch')
DATA = os.path.join(BATCH, 'data')
JLC = os.path.join(BASE, 'netlist_compare_v2', 'jlc_netlists')
EXPORT = os.path.join(TOOLS, 'layout_tools', 'export_board.py')
HEALTH_JS = open(os.path.join(BATCH, 'health.js'), encoding='utf-8').read()
OPEN_JS = open(os.path.join(BATCH, 'open_doc.js'), encoding='utf-8').read()

BOARDS = [
    ('B03-1_MEMORY', 'd760df1fa8af5bfc'),
    ('B03-2_MEMORY', '7f08bbdec72478d8'),
    ('B03-3_MEMORY', '7ce97899ea288f46'),
    ('B03-4_MEMORY', '822ec5745398cfb8'),
    ('B03-5_MEMORY', '42f9160329b94bb4'),
    ('B03-6_MEMORY', 'e4b2cb67c3463844'),
    ('B03-7_MEMORY', '046a237b7518687e'),
    ('B03-8_MEMORY', 'c03b63553aa7180b'),
]

RETRY_WAIT = 30
MAX_RETRY = 3


def health():
    res, err = run(HEALTH_JS, timeout=90)
    if err:
        return False, 'bridge:' + err
    d = json.loads(res)
    if d.get('edaConnected') is True:
        return True, res
    return False, res


def open_doc(uuid):
    res, err = run(OPEN_JS.replace('__UUID__', uuid), timeout=90)
    if err:
        return False, 'bridge:' + err
    d = json.loads(res)
    ok = d.get('uuidMatch') is True and not d.get('error')
    return ok, res


def retry(label, fn, arg=None):
    last = ''
    for i in range(1, MAX_RETRY + 1):
        ok, info = fn(arg) if arg is not None else fn()
        print(f'    [{label}] 尝试{i}: {"OK" if ok else "FAIL"} {info[:220]}', flush=True)
        if ok:
            return True, info
        last = info
        if i < MAX_RETRY:
            print(f'    [{label}] 等待{RETRY_WAIT}秒后重试...', flush=True)
            time.sleep(RETRY_WAIT)
    return False, last


def cat_of(des):
    if des.startswith('LED'):
        return 'LED'
    for p in ('U', 'RP', 'R', 'Q', 'J'):
        if des.startswith(p):
            return p
    return 'OTHER'


def line(c):
    pins = ','.join(f"{p['n']}@({p['x']},{p['y']})={p.get('net','')}" for p in c.get('pins', []))
    return (f"  {c['des']:<12} x={c['x']:>9} y={c['y']:>9} rot={c['rot']:>4} "
            f"layer={c.get('layer')} fp={c.get('fp','')} pins[{pins}]")


def sign_info(vals):
    pos = [v for v in vals if v > 0]
    neg = [v for v in vals if v < 0]
    zero = [v for v in vals if v == 0]
    return (f"n={len(vals)} 正={len(pos)} 负={len(neg)} 零={len(zero)} "
            f"min={min(vals) if vals else None} max={max(vals) if vals else None}")


def probe(data):
    comps = [c for c in data['comps'] if c.get('des')]
    groups = {}
    for c in comps:
        groups.setdefault(cat_of(c['des']), []).append(c)
    lines = []
    for g in ('U', 'LED', 'Q', 'R', 'RP', 'J'):
        cs = groups.get(g, [])
        ys = [float(c['y']) for c in cs]
        lines.append(f"  {g:<4} y符号/范围: {sign_info(ys) if ys else '无该类别'}")

    # J 逐个 y 值
    jl = []
    for c in groups.get('J', []):
        pys = [float(p['y']) for p in c.get('pins', [])]
        jl.append(f"  J {c['des']}: center_y={c['y']} pins_y范围=[{min(pys) if pys else None},{max(pys) if pys else None}] pins={len(pys)}")
    lines.append('  排针J逐板y值:')
    lines.extend(jl if jl else ['    无J'])

    # LED 节距分组
    ledys = sorted(float(c['y']) for c in groups.get('LED', []))
    diffs = [round(abs(ledys[i] - ledys[i-1]), 2) for i in range(1, len(ledys))]
    bands = {}
    for d in diffs:
        bands[d] = bands.get(d, 0) + 1
    lines.append(f"  LED节距分组(相邻|y|差): {dict(sorted(bands.items()))} (n={len(ledys)}, 共{len(diffs)}段)")

    # 背面 SMD (Q/R/RP) 按 layer 分组的 x 范围
    for g in ('Q', 'R', 'RP'):
        for lay in sorted({c.get('layer') for c in groups.get(g, [])}):
            xs = [float(c['x']) for c in groups.get(g, []) if c.get('layer') == lay]
            lines.append(f"  {g} layer={lay} x范围=[{min(xs) if xs else None},{max(xs) if xs else None}] n={len(xs)}")
    return '\n'.join(lines)


def baseline_text(board, uuid, data, net_count):
    comps = data['comps']
    out = []
    out.append(f'# {board} 固定对象基线（阶段1从 EDA 重新导出，唯一事实来源）')
    out.append(f'导出时间: {datetime.datetime.now().isoformat(timespec="seconds")}')
    out.append(f'doc uuid: {data.get("doc",{}).get("uuid")}  期望: {uuid}')
    out.append(f'器件总数: {len(comps)}  焊盘总数(allPads): {data.get("nPads")}  网表文件数: {net_count}')
    out.append('')
    out.append('## 板框 outline (polyline polygon)')
    for o in data.get('outline', []):
        out.append(f'  layer={o.get("layer")} polygon={o.get("polygon")}')
    out.append('')
    for g in ('J', 'LED', 'Q', 'R', 'RP'):
        out.append(f'## {g} 固定对象')
        cs = [c for c in comps if cat_of(c['des']) == g]
        for c in sorted(cs, key=lambda x: x['des']):
            out.append(line(c))
        if not cs:
            out.append('  （无）')
        out.append('')
    out.append('## 坐标系探测（供阶段2 strict_check.py 判据）')
    out.append(probe(data))
    out.append('')
    return '\n'.join(out)


def main():
    for board, uuid in BOARDS:
        print(f'\n===== {board}  uuid={uuid} =====', flush=True)
        # 1 health
        ok, info = retry('health', health)
        if not ok:
            print(f'!! {board} health 连续{MAX_RETRY}次失败，停止。最后: {info[:300]}', flush=True)
            sys.exit(1)
        # 2 openProject + openDocument + uuid 校验
        ok, info = retry('openDocument', open_doc, uuid)
        if not ok:
            print(f'!! {board} 打开文档/uuid校验 连续{MAX_RETRY}次失败，停止。最后: {info[:300]}', flush=True)
            sys.exit(1)
        # 3 导出
        outf = os.path.join(DATA, f'{board}_board.json')
        r = subprocess.run([sys.executable, '-I', EXPORT, uuid, outf],
                           capture_output=True, text=True, timeout=180)
        print(f'    [export] rc={r.returncode} {r.stdout.strip()[:200]} {r.stderr.strip()[:200]}', flush=True)
        if r.returncode != 0 or not os.path.exists(outf):
            print(f'!! {board} 导出失败，停止。', flush=True)
            sys.exit(1)
        data = json.load(open(outf, encoding='utf-8'))
        if data.get('doc', {}).get('uuid') != uuid:
            print(f'!! {board} 导出数据 uuid 不符: {data.get("doc",{}).get("uuid")} != {uuid}，停止。', flush=True)
            sys.exit(1)
        # 4 网表
        nl_dir = os.path.join(DATA, f'{board}_netlist')
        os.makedirs(nl_dir, exist_ok=True)
        nets = glob.glob(os.path.join(JLC, f'{board}__*.net'))
        for n in nets:
            shutil.copy(n, os.path.join(nl_dir, os.path.basename(n)))
        if not nets:
            print(f'    [WARN] {board} 未找到网表文件，需从 pins 重建', flush=True)
        # 5 基线 + 探测
        bl = os.path.join(DATA, f'{board}_baseline.txt')
        open(bl, 'w', encoding='utf-8').write(baseline_text(board, uuid, data, len(nets)))
        print(f'    [done] {board}: board.json + netlist({len(nets)}) + baseline.txt', flush=True)
        print('    ---- 坐标系探测 ----', flush=True)
        for ln in probe(data).split('\n'):
            print('    ' + ln, flush=True)
    print('\n===== 8 板全部导出完成 =====', flush=True)


if __name__ == '__main__':
    main()
