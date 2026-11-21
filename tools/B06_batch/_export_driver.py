#!/usr/bin/env python3
"""B06 组阶段1导出驱动：health -> openProject+openDocument+uuid校验 -> 导出 -> 网表 -> 固定对象基线 -> 坐标系探测。
只读导出，不修改任何坐标。异常重试: 等30秒 x3；仍失败即停止并汇报。
"""
import sys, os, json, time, shutil, glob, subprocess, datetime, re

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 工程根
TOOLS = os.path.join(BASE, 'tools')
sys.path.insert(0, TOOLS)
from bridge_run import run  # noqa: E402

BATCH = os.path.join(TOOLS, 'B06_batch')
DATA = os.path.join(BATCH, 'data')
JLC = os.path.join(BASE, 'netlist_compare_v2', 'jlc_netlists')
EXPORT = os.path.join(TOOLS, 'layout_tools', 'export_board.py')
HEALTH_JS = open(os.path.join(BATCH, 'health.js'), encoding='utf-8').read()
OPEN_JS = open(os.path.join(BATCH, 'open_doc.js'), encoding='utf-8').read()

BOARDS = [
    ('B06-1_CONV2', '1065a48992fe514e'),
    ('B06-2_CONV2', 'b4821cc3c9ac1c41'),
    ('B06-3_CONV2', '3faffcdc699b4571'),
    ('B06-4_CONV2', '8b2be0a7c5d0d05d'),
    ('B06-5_CONV2', '8f37d401e8303546'),
    ('B06-6_CONV2', '55d63dec0f1ca079'),
    ('B06-7_CONV2', 'a2e6de1206f77143'),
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


def outline_dims(data):
    """从板框 polygon 提取 x/y 范围与尺寸(mil)。polygon 形如 ['R',x1,y1,x2,y2,...]。"""
    xs, ys = [], []
    polys = []
    for o in data.get('outline', []):
        poly = o.get('polygon')
        polys.append(poly)
        if not isinstance(poly, list):
            continue
        nums = []
        for tok in poly:
            if isinstance(tok, (int, float)):
                nums.append(float(tok))
            elif isinstance(tok, str):
                nums += [float(m) for m in re.findall(r'-?\d+\.?\d*', tok)]
        # 数字按 (x,y) 成对
        for i in range(0, len(nums) - 1, 2):
            xs.append(nums[i]); ys.append(nums[i + 1])
    if not xs or not ys:
        return {'x_range': None, 'y_range': None, 'width_mil': None,
                'height_mil': None, 'width_mm': None, 'height_mm': None,
                'layer': [o.get('layer') for o in data.get('outline', [])],
                'polygon': polys}
    w = max(xs) - min(xs); h = max(ys) - min(ys)
    return {'x_range': [min(xs), max(xs)], 'y_range': [min(ys), max(ys)],
            'width_mil': round(w, 2), 'height_mil': round(h, 2),
            'width_mm': round(w * 25.4 / 1000, 2), 'height_mm': round(h * 25.4 / 1000, 2),
            'layer': [o.get('layer') for o in data.get('outline', [])],
            'polygon': polys}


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


def count_net_groups(net_files):
    """统计网表文件内的网络组数（Protel 格式中以 '(' 单独成行的块数）。"""
    per = {}
    for f in net_files:
        try:
            with open(f, encoding='utf-8', errors='ignore') as fh:
                n = sum(1 for ln in fh if ln.strip() == '(')
            per[os.path.basename(f)] = n
        except Exception as e:
            per[os.path.basename(f)] = 'ERR:' + str(e)
    return per


def board_summary(board, uuid, data, nets, net_groups):
    comps = [c for c in data['comps'] if c.get('des')]
    groups = {}
    for c in comps:
        groups.setdefault(cat_of(c['des']), []).append(c)
    counts = {g: len(groups.get(g, [])) for g in ('U', 'LED', 'Q', 'R', 'RP', 'J')}
    pins_total = sum(len(c.get('pins', [])) for c in data['comps'])
    dims = outline_dims(data)
    # y 符号摘要
    ysign = {}
    for g in ('U', 'LED', 'Q', 'R'):
        ys = [float(c['y']) for c in groups.get(g, [])]
        ysign[g] = {'pos': sum(1 for v in ys if v > 0), 'neg': sum(1 for v in ys if v < 0),
                    'zero': sum(1 for v in ys if v == 0)}
    jys = [{'des': c['des'], 'center_y': c['y']} for c in groups.get('J', [])]
    # LED 节距
    ledys = sorted(float(c['y']) for c in groups.get('LED', []))
    diffs = [round(abs(ledys[i] - ledys[i-1]), 2) for i in range(1, len(ledys))]
    bands = {}
    for d in diffs:
        bands[str(d)] = bands.get(str(d), 0) + 1
    # 背面 SMD x 范围
    backsmd = {}
    for g in ('Q', 'R', 'RP'):
        for lay in sorted({c.get('layer') for c in groups.get(g, [])}):
            xs = [float(c['x']) for c in groups.get(g, []) if c.get('layer') == lay]
            backsmd[f'{g}_layer{lay}'] = [min(xs), max(xs)] if xs else None
    return {
        'board': board, 'uuid': uuid,
        'export_uuid': data.get('doc', {}).get('uuid'),
        'outline': dims,
        'device_counts': counts,
        'allPads': data.get('nPads'), 'pins_total': pins_total,
        'y_sign': ysign, 'J_y_values': jys,
        'LED_pitch_bands': bands, 'LED_count': len(ledys),
        'back_smd_x_range': backsmd,
        'netlist_files': [os.path.basename(f) for f in nets],
        'net_groups': net_groups,
    }


def baseline_text(board, uuid, data, net_count, net_groups):
    comps = data['comps']
    out = []
    out.append(f'# {board} 固定对象基线（阶段1从 EDA 重新导出，唯一事实来源）')
    out.append(f'导出时间: {datetime.datetime.now().isoformat(timespec="seconds")}')
    out.append(f'doc uuid: {data.get("doc",{}).get("uuid")}  期望: {uuid}')
    out.append(f'器件总数: {len(comps)}  焊盘总数(allPads): {data.get("nPads")}  网表文件数: {net_count}')
    out.append(f'网表网络组数: {net_groups}')
    out.append('')
    out.append('## 板框 outline (polyline polygon, layer 11)')
    dims = outline_dims(data)
    out.append(f'  板框尺寸: {dims["width_mil"]} x {dims["height_mil"]} mil '
               f'({dims["width_mm"]} x {dims["height_mm"]} mm)')
    out.append(f'  x范围: {dims["x_range"]}  y范围: {dims["y_range"]}')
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
    out.append('## U 类别（y符号探测对象）')
    cs = [c for c in comps if cat_of(c['des']) == 'U']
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
    summaries = []
    for board, uuid in BOARDS:
        print(f'\n===== {board}  uuid={uuid} =====', flush=True)
        # 1 health (JS 顶层 return)
        ok, info = retry('health', health)
        if not ok:
            print(f'!! {board} health 连续{MAX_RETRY}次失败，停止。最后: {info[:300]}', flush=True)
            sys.exit(1)
        # 2 openProject + openDocument + uuid 校验（不符立即停）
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
        net_groups = count_net_groups(nets)
        # 5 基线 + 探测
        bl = os.path.join(DATA, f'{board}_baseline.txt')
        open(bl, 'w', encoding='utf-8').write(baseline_text(board, uuid, data, len(nets), net_groups))
        # 6 汇总
        s = board_summary(board, uuid, data, nets, net_groups)
        summaries.append(s)
        print(f'    [done] {board}: board.json + netlist({len(nets)}) + baseline.txt', flush=True)
        print('    ---- 坐标系探测 ----', flush=True)
        for ln in probe(data).split('\n'):
            print('    ' + ln, flush=True)
    # 保存汇总
    with open(os.path.join(DATA, '_summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summaries, f, ensure_ascii=False, indent=2)
    print(f'\n===== {len(summaries)} 板全部导出完成 =====', flush=True)


if __name__ == '__main__':
    main()
