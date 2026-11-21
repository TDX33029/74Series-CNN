#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段1导出总驱动：B08~B13 共21板。
每板: health(JS顶层return) -> openProject+openDocument+uuid校验 -> export_board.py
      -> 复制网表 -> 生成 baseline -> 统计。异常等30秒重试3次；uuid不符立即停。
"""
import sys, os, json, time, subprocess, shutil, glob, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
TOOLS = os.path.join(ROOT, 'tools')
BRIDGE = os.path.join(TOOLS, 'bridge_run.py')
EXPORT = os.path.join(TOOLS, 'layout_tools', 'export_board.py')
NETSRC = os.path.join(ROOT, 'netlist_compare_v2', 'jlc_netlists')
PROJ = '86c1d8c59be2462ebb49fab075a5c297'
WORK = os.path.dirname(os.path.abspath(__file__))

BOARDS = [
    ('B08', 'B08-1_FC1', '4f81754cd74e0db5'),
    ('B08', 'B08-2_FC1', '74569a84d897032a'),
    ('B08', 'B08-3_FC1', '02934d45a8fe13ce'),
    ('B08', 'B08-4_FC1', 'bee5fd029b4385d7'),
    ('B08', 'B08-5_FC1', 'ddfb9317af5b3188'),
    # 任务提示词写作 6caed05b388ce0db5(17位，多一个尾巴5)，BOARD_PROCESS_ORDER.json 权威值为 16 位
    ('B08', 'B08-6_FC1', '6caed05b388ce0db'),
    ('B09', 'B09-1_FC2', '8a3a76f2e90b7946'),
    ('B09', 'B09-2_FC2', '4712cbb3e3f11a83'),
    ('B09', 'B09-3_FC2', '4236c1ccc276d795'),
    ('B09', 'B09-4_FC2', '357e1e067f4cd1fb'),
    ('B09', 'B09-5_FC2', 'b94e38305e494377'),
    ('B09', 'B09-6_FC2', 'dc4f2f8110611757'),
    ('B10', 'B10-1_ARGMAX', '69883b70d43d1c78'),
    ('B10', 'B10-2_ARGMAX', 'fbb1615f3c6c77ed'),
    ('B11', 'B11-1_BUSFAB', '5f343c18d39c83a3'),
    ('B11', 'B11-2_BUSFAB', '2e26629e9e9ccc81'),
    ('B12', 'B12-1_HOSTIO', '82016c92d0eb15b6'),
    ('B12', 'B12-2_HOSTIO', '0a492c0aa955e7cc'),
    ('B12', 'B12-3_HOSTIO', '19fcdf94ef2e226b'),
    ('B13', 'B13_LUT_REF', 'af41eacfd0e7736e'),
]

HEALTH_JS = r"""
const pi = await eda.dmt_Project.getCurrentProjectInfo();
const di = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({ok:true, edaAlive:true, projectUuid:(pi&&pi.uuid)||null, docUuid:(di&&di.uuid)||null, docType:(di&&di.documentType)||null});
"""


def write_js(name, code):
    p = os.path.join(WORK, name)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(code)
    return p


def run_js_file(js_path, out_path, timeout=90):
    r = subprocess.run([sys.executable, '-I', BRIDGE, js_path, out_path],
                       capture_output=True, text=True, encoding='utf-8', timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f'bridge_run rc={r.returncode} stdout={r.stdout[:300]} stderr={r.stderr[:300]}')
    if not os.path.exists(out_path):
        raise RuntimeError(f'no output file {out_path}; stdout={r.stdout[:300]}')
    return open(out_path, encoding='utf-8').read()


def js_result(text):
    d = json.loads(text)
    if isinstance(d, dict) and d.get('__error'):
        return d
    return d


def health_check():
    """JS 顶层 return 的 health 确认。返回 (ok, info)。"""
    js = write_js('_health.js', HEALTH_JS)
    out = os.path.join(WORK, '_health_result.json')
    txt = run_js_file(js, out)
    d = js_result(txt)
    ok = bool(d.get('edaAlive')) and d.get('projectUuid') == PROJ
    return ok, d


def open_board(uuid):
    code = f"""
const PROJ='{PROJ}';
const TARGET='{uuid}';
await eda.dmt_Project.openProject(PROJ);
await eda.dmt_EditorControl.openDocument(TARGET);
await new Promise(r=>setTimeout(r,2000));
const di = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!di || di.uuid!==TARGET) return JSON.stringify({{__error:'UUID MISMATCH', expected:TARGET, got:(di&&di.uuid)||null, docType:(di&&di.documentType)||null}});
return JSON.stringify({{ok:true, uuid:di.uuid, docType:di.documentType}});
"""
    js = write_js('_open.js', code)
    out = os.path.join(WORK, '_open_result.json')
    txt = run_js_file(js, out)
    return js_result(txt)


def open_and_verify(uuid):
    """打开文档并以 health(顶层return) 复核当前 doc uuid；桥接瞬断但文档实际已打开也算成功。"""
    err = ''
    hinfo = {}
    try:
        ores = open_board(uuid)
        if ores.get('__error') == 'UUID MISMATCH':
            raise UUIDMismatch(f'openDocument uuid mismatch: {ores}')
        if ores.get('__error'):
            return ores
        if ores.get('uuid') == uuid:
            return ores
        err = f'open returned uuid={ores.get("uuid")}'
    except Exception as e:
        err = str(e)
    # 桥接报错时以 health 复核实际文档
    try:
        hres, hinfo = health_check()
        if hinfo.get('docUuid') == uuid:
            return {'ok': True, 'uuid': uuid, 'docType': hinfo.get('docType'), 'note': 'verified_by_health_after_bridge_error'}
        if hinfo.get('docUuid') and hinfo.get('docUuid') != uuid:
            raise UUIDMismatch(f'health uuid mismatch: expected {uuid} got {hinfo.get("docUuid")}')
    except UUIDMismatch:
        raise
    except Exception:
        pass
    return {'__error': 'OPEN_VERIFY_FAILED', 'expected': uuid, 'detail': err, 'health': hinfo}


class UUIDMismatch(Exception):
    pass


def retry(fn, what, attempts=3, wait=30):
    """异常等30秒重试3次。返回 (ok, result, errmsg)。UUID不符不重试直接抛。"""
    last = ''
    for i in range(1, attempts + 1):
        try:
            res = fn()
            return True, res, ''
        except UUIDMismatch:
            raise
        except Exception as e:
            last = f'第{i}次异常: {e}'
            print(f'    [RETRY] {what} {last}', flush=True)
            if i < attempts:
                time.sleep(wait)
    return False, None, last


def classify(des):
    if des.startswith('LED'):
        return 'LED'
    if des.startswith('RP'):
        return 'RP'
    if des.startswith('R'):
        return 'R'
    if des.startswith('Q'):
        return 'Q'
    if des.startswith('J'):
        return 'J'
    if des.startswith('U'):
        return 'U'
    return 'OTHER'


def comp_line(c):
    pins = ','.join(f"{p.get('n')}@({p.get('x')},{p.get('y')})={p.get('net','')}"
                    for p in c.get('pins', []))
    return (f"  {c.get('des'):<16s} x={c.get('x'):>10} y={c.get('y'):>10} "
            f"rot={c.get('rot'):>4} layer={c.get('layer')} fp={c.get('fp','')} "
            f"pins[{pins}]")


def make_baseline(board, uuid, data, netfiles, out_path):
    comps = data.get('comps', [])
    cnt = {'U': 0, 'LED': 0, 'Q': 0, 'R': 0, 'RP': 0, 'J': 0, 'OTHER': 0}
    groups = {k: [] for k in cnt}
    for c in comps:
        k = classify(c.get('des', ''))
        cnt[k] += 1
        groups[k].append(c)
    nPads = data.get('nPads')
    if nPads is None:
        nPads = len(data.get('allPads', []))
    net_groups = {}
    for nf in netfiles:
        try:
            net_groups[os.path.basename(nf)] = sum(
                1 for ln in open(nf, encoding='utf-8', errors='replace')
                if ln.strip().startswith('NET'))
        except Exception:
            net_groups[os.path.basename(nf)] = -1
    lines = []
    lines.append(f'# {board} 固定对象基线（阶段1从 EDA 重新导出，唯一事实来源）')
    lines.append(f'导出时间: {datetime.datetime.now().isoformat(timespec="seconds")}')
    lines.append(f'doc uuid: {data.get("doc",{}).get("uuid")}  期望: {uuid}  '
                 f'{"一致" if data.get("doc",{}).get("uuid")==uuid else "不一致!!"}')
    lines.append(f'器件总数: {len(comps)}  焊盘总数(allPads): {nPads}  网表文件数: {len(netfiles)}')
    lines.append(f'网表网络组数: {net_groups}')
    lines.append(f'器件分类计数: U={cnt["U"]} LED={cnt["LED"]} Q={cnt["Q"]} R={cnt["R"]} RP={cnt["RP"]} J={cnt["J"]}'
                 + (f' OTHER={cnt["OTHER"]}' if cnt['OTHER'] else ''))
    lines.append('')
    lines.append('## 板框 outline (polyline polygon)')
    for o in data.get('outline', []):
        poly = o.get('polygon')
        lines.append(f'  layer={o.get("layer")} polygon={poly}')
    # 板框范围
    xs, ys = [], []
    for o in data.get('outline', []):
        poly = o.get('polygon') or []
        for i in range(2, len(poly) - 3, 4):
            try:
                xs.append(float(poly[i])); xs.append(float(poly[i]) + float(poly[i+2]))
                ys.append(float(poly[i+1])); ys.append(float(poly[i+1]) + float(poly[i+3]))
            except Exception:
                pass
    if xs and ys:
        lines.append(f'  板框范围: x[{min(xs):.2f},{max(xs):.2f}] y[{min(ys):.2f},{max(ys):.2f}] '
                     f'尺寸约 {max(xs)-min(xs):.2f} x {max(ys)-min(ys):.2f} mil')
    for k in ['J', 'LED', 'Q', 'R', 'RP']:
        lines.append('')
        lines.append(f'## {k} 固定对象 (共{len(groups[k])}个)')
        for c in sorted(groups[k], key=lambda c: c.get('des', '')):
            lines.append(comp_line(c))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return cnt, nPads, net_groups


def board_inside(data):
    """判断器件是否在板框内：统计中心落在板框 bbox 内的器件数。"""
    xs, ys = [], []
    for o in data.get('outline', []):
        poly = o.get('polygon') or []
        for i in range(2, len(poly) - 3, 4):
            try:
                xs.append(float(poly[i])); xs.append(float(poly[i]) + float(poly[i+2]))
                ys.append(float(poly[i+1])); ys.append(float(poly[i+1]) + float(poly[i+3]))
            except Exception:
                pass
    if not xs or not ys:
        return None, 0
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    comps = data.get('comps', [])
    inside = 0
    for c in comps:
        x, y = c.get('x'), c.get('y')
        if x is None or y is None:
            continue
        if x0 <= x <= x1 and y0 <= y <= y1:
            inside += 1
    return (x0, x1, y0, y1), inside


def export_board(uuid, out_json):
    r = subprocess.run([sys.executable, '-I', EXPORT, uuid, out_json],
                       capture_output=True, text=True, encoding='utf-8', timeout=200)
    if r.returncode != 0:
        raise RuntimeError(f'export_board rc={r.returncode} stdout={r.stdout[:400]} stderr={r.stderr[:400]}')
    if not os.path.exists(out_json):
        raise RuntimeError(f'no board json {out_json}')
    return r.stdout.strip()


def main():
    start = int(os.environ.get('EXPORT_START', '0'))
    summary = []
    for idx, (grp, board, uuid) in enumerate(BOARDS):
        if idx < start:
            continue
        print(f'===== {board} uuid={uuid} =====', flush=True)
        rec = {'group': grp, 'board': board, 'uuid': uuid, 'ok': False}
        # health
        hretry_ok, hres, _ = retry(lambda: health_check(), f'{board} health')
        hok, hinfo = hres if hres else (False, {})
        if not hretry_ok or not hok:
            rec['error'] = f'health failed: {hinfo}'
            print('  停止:', rec['error'], flush=True)
            summary.append(rec); break
        print(f'  health OK project={hinfo.get("projectUuid")}', flush=True)
        # open + uuid verify (uuid mismatch -> stop immediately)
        try:
            o_retry_ok, ores, oerr = retry(lambda: open_and_verify(uuid), f'{board} open')
        except UUIDMismatch as e:
            rec['error'] = f'UUID MISMATCH: {e}'
            print('  停止:', rec['error'], flush=True)
            summary.append(rec); break
        if not o_retry_ok or not ores or ores.get('__error') or not ores.get('ok') or ores.get('uuid') != uuid:
            rec['error'] = f'open failed: {ores} {oerr}'
            print('  停止:', rec['error'], flush=True)
            summary.append(rec); break
        print(f'  open OK uuid={ores.get("uuid")} {ores.get("note","")}', flush=True)
        # export
        data_dir = os.path.join(TOOLS, f'{grp}_batch', 'data')
        out_json = os.path.join(data_dir, f'{board}_board.json')
        eok, eres, eerr = retry(lambda: export_board(uuid, out_json), f'{board} export')
        if not eok:
            rec['error'] = f'export failed: {eerr}'
            print('  停止:', rec['error'], flush=True)
            summary.append(rec); break
        print('  ' + eres, flush=True)
        data = json.load(open(out_json, encoding='utf-8'))
        # 二次校验 doc uuid
        if data.get('doc', {}).get('uuid') != uuid:
            rec['error'] = f'export doc uuid mismatch: {data.get("doc")}'
            print('  停止:', rec['error'], flush=True)
            summary.append(rec); break
        # netlist copy
        ndir = os.path.join(data_dir, f'{board}_netlist')
        os.makedirs(ndir, exist_ok=True)
        src = glob.glob(os.path.join(NETSRC, f'{board}__*.net'))
        for f in src:
            shutil.copy2(f, os.path.join(ndir, os.path.basename(f)))
        netfiles = sorted(glob.glob(os.path.join(ndir, '*.net')))
        # baseline
        base_path = os.path.join(data_dir, f'{board}_baseline.txt')
        cnt, nPads, net_groups = make_baseline(board, uuid, data, netfiles, base_path)
        bbox, inside = board_inside(data)
        rec.update({
            'ok': True,
            'export_line': eres,
            'n_comps': len(data.get('comps', [])),
            'n_pads_all': nPads,
            'n_pads_pins': sum(len(c.get('pins', [])) for c in data.get('comps', [])),
            'counts': cnt,
            'led': cnt['LED'],
            'led_template': 21 if cnt['LED'] <= 24 else 32,
            'netlist_count': len(netfiles),
            'netlist_names': [os.path.basename(f) for f in netfiles],
            'net_groups': net_groups,
            'net_rebuilt': False,
            'bbox': bbox,
            'inside_count': inside,
            'outline_layers': [o.get('layer') for o in data.get('outline', [])],
        })
        if not netfiles:
            rec['net_rebuilt'] = True
        print(f'  统计: comps={rec["n_comps"]} pads={nPads} LED={cnt["LED"]} '
              f'U={cnt["U"]} Q={cnt["Q"]} R={cnt["R"]} RP={cnt["RP"]} J={cnt["J"]} '
              f'net={len(netfiles)} 板内={inside}/{rec["n_comps"]}', flush=True)
        summary.append(rec)

    out_sum = os.path.join(WORK, 'export_summary.json')
    json.dump(summary, open(out_sum, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\nSUMMARY saved -> {out_sum}  total={len(summary)} ok={sum(1 for r in summary if r["ok"])}', flush=True)


if __name__ == '__main__':
    main()
