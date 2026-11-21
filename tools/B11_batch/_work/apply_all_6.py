#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B11/B12/B13 共6板 完整A+B布局 串行应用到 EDA 的编排器。

每板串行流程(任一FAIL回滚该板并停下):
  health -> 独占写锁 -> openDocument校验uuid -> 备份before ->
  apply_xy(X+Y+Rotation+Layer) -> 重导出after -> verify_led_layout(after,board) ->
  strict_check_all(after) -> 真DRC(eda_drc.py, Clearance=0) -> 固定对象核对(板框/J)

特性: EDA独占(49620)、桥接瞬断重试、失败回滚、全过程结果落盘。
用法: python -I apply_all_6.py --all   或   python -I apply_all_6.py --board B11-1_BUSFAB
"""
import sys, os, json, time, subprocess, argparse, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
TOOLS = os.path.join(ROOT, 'tools')
sys.path.insert(0, TOOLS)
from bridge_run import run
import eda_lock

PROJ = '86c1d8c59be2462ebb49fab075a5c297'
PORT = 49620
# Windows 子进程在 -I 下忽略 PYTHONIOENCODING, stdout 为中文 GBK; 捕获时用 gbk 解码
APPLY = os.path.join(TOOLS, 'layout_tools', 'apply_xy.py')
VERIFY = os.path.join(TOOLS, 'layout_tools', 'verify_led_layout.py')
STRICT = os.path.join(TOOLS, 'layout_tools', 'strict_check_all.py')
DRC_PY = os.path.join(TOOLS, 'eda_drc.py')
EXPORT_JS = os.path.join(TOOLS, 'layout_tools', 'export_current.js')

def grp_applied(group):
    d = os.path.join(TOOLS, f'{group}_batch', 'applied')
    os.makedirs(d, exist_ok=True)
    return d

BOARDS = [
    {'name': 'B11-1_BUSFAB', 'group': 'B11', 'uuid': '5f343c18d39c83a3',
     'layout': os.path.join(TOOLS, 'B11_batch', 'plans', 'B11-1_BUSFAB', 'layout.json'),
     'board': os.path.join(TOOLS, 'B11_batch', 'data', 'B11-1_BUSFAB_board.json')},
    {'name': 'B11-2_BUSFAB', 'group': 'B11', 'uuid': '2e26629e9e9ccc81',
     'layout': os.path.join(TOOLS, 'B11_batch', 'plans', 'B11-2_BUSFAB', 'layout.json'),
     'board': os.path.join(TOOLS, 'B11_batch', 'data', 'B11-2_BUSFAB_board.json')},
    {'name': 'B12-1_HOSTIO', 'group': 'B12', 'uuid': '82016c92d0eb15b6',
     'layout': os.path.join(TOOLS, 'B12_batch', 'plans', 'B12-1_HOSTIO', 'layout.json'),
     'board': os.path.join(TOOLS, 'B12_batch', 'data', 'B12-1_HOSTIO_board.json')},
    {'name': 'B12-2_HOSTIO', 'group': 'B12', 'uuid': '0a492c0aa955e7cc',
     'layout': os.path.join(TOOLS, 'B12_batch', 'plans', 'B12-2_HOSTIO', 'layout.json'),
     'board': os.path.join(TOOLS, 'B12_batch', 'data', 'B12-2_HOSTIO_board.json')},
    {'name': 'B12-3_HOSTIO', 'group': 'B12', 'uuid': '19fcdf94ef2e226b',
     'layout': os.path.join(TOOLS, 'B12_batch', 'plans', 'B12-3_HOSTIO', 'layout.json'),
     'board': os.path.join(TOOLS, 'B12_batch', 'data', 'B12-3_HOSTIO_board.json')},
    {'name': 'B13_LUT_REF', 'group': 'B13', 'uuid': 'af41eacfd0e7736e',
     'layout': os.path.join(TOOLS, 'B13_batch', 'plans', 'B13_LUT_REF', 'layout.json'),
     'board': os.path.join(TOOLS, 'B13_batch', 'data', 'B13_LUT_REF_board.json')},
]

def log(*a):
    print(*a, flush=True)

def bridge_health():
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/health', timeout=5) as r:
            d = json.loads(r.read().decode())
        return d.get('service') == 'easyeda-bridge' and bool(d.get('edaConnected')), d
    except Exception as e:
        return False, {'error': str(e)}

def run_retry(code, timeout=180, tries=4, delay=4):
    """桥接瞬断重试: 仅对传输层 err 重试; 业务 __error 原样返回。"""
    last = None
    for i in range(tries):
        res, err = run(code, timeout=timeout)
        if not err:
            return res, None
        last = err
        log(f'    [桥接重试 {i+1}/{tries}] {str(err)[:160]}')
        time.sleep(delay)
    return None, last

def js_result(res):
    if res is None:
        return None
    d = json.loads(res)
    if isinstance(d, dict) and d.get('__error'):
        return {'__error': d['__error'], 'raw': d}
    return d

def open_and_verify(uuid):
    js = f"""
const PI='{PROJ}'; const TARGET='{uuid}';
const pi=await eda.dmt_Project.getCurrentProjectInfo();
if(!pi || pi.uuid!==PI){{ const ok=await eda.dmt_Project.openProject(PI); if(!ok) return JSON.stringify({{__error:'openProject failed'}}); }}
await eda.dmt_EditorControl.openDocument(TARGET);
await new Promise(r=>setTimeout(r,1800));
const di=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!di || di.uuid!==TARGET) return JSON.stringify({{__error:'UUID MISMATCH',expected:TARGET,got:(di&&di.uuid)||null,docType:(di&&di.documentType)||null}});
return JSON.stringify({{ok:true,uuid:di.uuid,docType:di.documentType,projectUuid:(pi&&pi.uuid)||null}});
"""
    res, err = run_retry(js, timeout=120)
    if err:
        return False, {'error': err}
    d = js_result(res)
    if not d or d.get('__error'):
        return False, d
    return True, d

def export_dump(uuid, outf):
    js = open(EXPORT_JS, encoding='utf-8').read().replace('__UUID__', uuid)
    res, err = run_retry(js, timeout=150)
    if err:
        return False, {'error': err}
    d = js_result(res)
    if not d or d.get('__error') or 'comps' not in d:
        return False, d or {'error': 'bad dump'}
    with open(outf, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    return True, {'comps': len(d['comps']), 'pads': sum(len(c['pins']) for c in d['comps']),
                  'outline': len(d['outline']), 'path': outf}

def apply_layout(uuid, layout_path, result_path):
    """apply_xy.py 内含 X/Y/Rotation/Layer 同时设置 + doc.uuid 校验 + 回读一致性硬校验。"""
    last = ''
    for i in range(4):
        p = subprocess.run([sys.executable, '-I', APPLY, uuid, layout_path, result_path],
                           cwd=ROOT, capture_output=True, text=True, encoding='gbk',
                           errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
        last = out
        if p.returncode == 0:
            try:
                d = json.load(open(result_path, encoding='utf-8'))
            except Exception:
                d = {}
            return True, {'rc': 0, 'applied': d.get('applied'), 'missing': d.get('missing'),
                          'saved': d.get('saved'), 'verify_n': len(d.get('verify', [])),
                          'out': out.strip()[:600]}
        log(f'    [apply 重试 {i+1}/4] rc={p.returncode} {out.strip()[:200]}')
        time.sleep(4)
    return False, {'rc': 'nonzero', 'out': last.strip()[:800]}

def pycheck(script, *args):
    p = subprocess.run([sys.executable, '-I', script, *args], cwd=ROOT,
                       capture_output=True, text=True, encoding='gbk',
                       errors='replace')
    return p.returncode, (p.stdout or '') + (p.stderr or '')

def drc_check(uuid):
    """运行 eda_drc.py(真DRC)，Clearance 必须为 0；传输层错误重试。"""
    last = ''
    for i in range(4):
        p = subprocess.run([sys.executable, '-I', DRC_PY, uuid], cwd=ROOT,
                           capture_output=True, text=True, encoding='gbk',
                           errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
        last = out
        if 'ERROR:' in out and p.returncode != 0:
            log(f'    [DRC 桥接重试 {i+1}/4] {out.strip()[:200]}')
            time.sleep(4)
            continue
        break
    cats = {}
    for line in last.splitlines():
        s = line.strip()
        if ':' in s and not s.startswith(('DRC', '非', 'FAIL', 'PASS', '[', 'ERROR')):
            k, v = s.rsplit(':', 1)
            v = v.strip()
            if v.isdigit():
                cats[k.strip()] = int(v)
    clearance = sum(n for k, n in cats.items() if 'Clearance' in k)
    ok = (p.returncode == 0 and clearance == 0)
    return ok, {'rc': p.returncode, 'clearance': clearance, 'cats': cats}, last.strip()

def readback_check(after, layout):
    """after dump 中每个 layout 对象的 x/y/rot/layer 必须与目标一致。"""
    am = {c['des']: c for c in after['comps']}
    bad = []
    for des, t in layout.items():
        c = am.get(des)
        if not c:
            bad.append({'des': des, 'err': 'missing'}); continue
        for k in ('x', 'y', 'rot', 'layer'):
            tv = t.get(k, {'rot': 90, 'layer': 1}.get(k, 0))
            av = c.get(k)
            if av is None or abs(float(av) - float(tv)) > 0.5:
                bad.append({'des': des, 'k': k, 'target': tv, 'actual': av})
    return bad

def fixed_check(after, board):
    errs = []
    bpo = [o.get('polygon') for o in board.get('outline', []) if o.get('polygon')]
    apo = [o.get('polygon') for o in after.get('outline', []) if o.get('polygon')]
    if apo != bpo:
        errs.append(f'板框polygon变动: before={bpo} after={apo}')
    jb = {c['des']: c for c in board['comps']
          if c['des'].startswith('J') and not c['des'].startswith('LED')}
    ja = {c['des']: c for c in after['comps']
          if c['des'].startswith('J') and not c['des'].startswith('LED')}
    if set(jb) != set(ja):
        errs.append(f'J集合变动: {set(jb)} vs {set(ja)}')
    for des in sorted(set(jb) & set(ja)):
        for k in ('x', 'y', 'rot', 'layer'):
            av, bv = ja[des].get(k), jb[des].get(k)
            try:
                if abs(float(av) - float(bv)) > 0.01:
                    errs.append(f'J {des} {k}变动: {bv}->{av}')
            except (TypeError, ValueError):
                if av != bv:
                    errs.append(f'J {des} {k}变动: {bv}->{av}')
    return errs, {'outline_polygons': apo,
                  'J': {d: {k: ja[d].get(k) for k in ('x','y','rot','layer')} for d in ja}}

def rollback(uuid, name, applied, layout_path, before_path):
    log(f'  === FAIL -> 回滚 {name} ===')
    before = json.load(open(before_path, encoding='utf-8'))
    bm = {c['des']: c for c in before['comps']}
    layout = json.load(open(layout_path, encoding='utf-8'))
    rb = {}
    for des in layout:
        c = bm.get(des)
        if c:
            rb[des] = {'x': c['x'], 'y': c['y'], 'rot': c['rot'], 'layer': c['layer']}
    rb_path = os.path.join(applied, f'{name}_rollback_layout.json')
    with open(rb_path, 'w', encoding='utf-8') as f:
        json.dump(rb, f, ensure_ascii=False, indent=1)
    ok, info = apply_layout(uuid, rb_path, os.path.join(applied, f'{name}_rollback_result.json'))
    rb_after = os.path.join(applied, f'{name}_rollback_after.json')
    ok2, info2 = export_dump(uuid, rb_after) if ok else (False, {})
    check = None
    if ok2:
        after = json.load(open(rb_after, encoding='utf-8'))
        check = readback_check(after, rb)
    log(f'  回滚 apply={ok} reexport={ok2} 回读不符={len(check) if check is not None else "N/A"}')
    return {'applied': ok, 'reexport': ok2, 'readback_bad': check}

def process_board(b):
    name, uuid = b['name'], b['uuid']
    applied = grp_applied(b['group'])
    before_p = os.path.join(applied, f'{name}_before.json')
    after_p = os.path.join(applied, f'{name}_after.json')
    result_p = os.path.join(applied, f'{name}_result.json')
    rec = {'board': name, 'uuid': uuid, 'steps': {}}
    log(f'\n########## {name} (uuid={uuid}) ##########')

    log('[1] health')
    ok, h = bridge_health()
    log(f'    health={ok} {h}')
    rec['steps']['health'] = {'ok': ok, 'info': h}
    if not ok:
        rec['final'] = 'FAIL at health'; json.dump(rec, open(result_p,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
        return False, rec

    log('[2] 写锁 acquire')
    rc = eda_lock.acquire(900)
    log(f'    lock rc={rc}')
    if rc != 0:
        rec['steps']['lock'] = {'ok': False, 'rc': rc}
        rec['final'] = 'FAIL at lock'; json.dump(rec, open(result_p,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
        return False, rec
    rec['steps']['lock'] = {'ok': True}

    try:
        log('[3] openDocument 校验 uuid')
        ok, info = open_and_verify(uuid)
        log(f'    open={ok} {info}')
        rec['steps']['open_uuid'] = {'ok': ok, 'info': info}
        if not ok:
            rec['final'] = 'FAIL at open_uuid'; return False, rec

        log('[4] 备份 before (EDA 重导出)')
        ok, info = export_dump(uuid, before_p)
        log(f'    before={ok} {info}')
        rec['steps']['before'] = {'ok': ok, 'info': info, 'path': before_p}
        if not ok:
            rec['final'] = 'FAIL at before'; return False, rec

        log('[5] apply_xy (X+Y+Rotation+Layer 同时设置 + 回读)')
        ok, info = apply_layout(uuid, b['layout'], os.path.join(applied, f'{name}_apply_result.json'))
        log(f'    apply={ok} {info}')
        rec['steps']['apply'] = {'ok': ok, 'info': info}
        if not ok:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at apply'; return False, rec

        log('[6] 重导出 after (EDA)')
        ok, info = export_dump(uuid, after_p)
        log(f'    after={ok} {info}')
        rec['steps']['after'] = {'ok': ok, 'info': info, 'path': after_p}
        if not ok:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at after'; return False, rec
        after = json.load(open(after_p, encoding='utf-8'))
        board = json.load(open(b['board'], encoding='utf-8'))
        layout = json.load(open(b['layout'], encoding='utf-8'))

        log('[6b] apply 回读核对 (after vs layout: x/y/rot/layer)')
        rb = readback_check(after, layout)
        log(f'    回读不符={len(rb)} {rb[:8]}')
        rec['steps']['readback'] = {'ok': not rb, 'bad': rb[:30]}
        if rb:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at readback'; return False, rec

        log('[7] verify_led_layout(after, board)')
        rc, out = pycheck(VERIFY, after_p, b['board'])
        log(f'    rc={rc}\n{out.strip()}')
        rec['steps']['verify_led'] = {'rc': rc, 'out': out.strip()}
        if rc != 0:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at verify_led'; return False, rec

        log('[8] strict_check_all(after)')
        rc, out = pycheck(STRICT, after_p)
        log(f'    rc={rc}\n{out.strip()}')
        rec['steps']['strict'] = {'rc': rc, 'out': out.strip()}
        if rc != 0:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at strict'; return False, rec

        log('[9] 真 DRC (eda_drc.py, Clearance=0)')
        ok, info, summ = drc_check(uuid)
        log(f'    drc_ok={ok} clearance={info.get("clearance")}\n{summ}')
        rec['steps']['drc'] = {'ok': ok, 'info': info, 'output': summ}
        if not ok:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at drc'; return False, rec

        log('[10] 固定对象核对 (板框/J, before vs after)')
        ferrs, fsnap = fixed_check(after, board)
        log(f'    固定对象差异={len(ferrs)} {ferrs}')
        rec['steps']['fixed'] = {'ok': not ferrs, 'errs': ferrs, 'snapshot': fsnap}
        if ferrs:
            rec['rollback'] = rollback(uuid, name, applied, b['layout'], before_p)
            rec['final'] = 'FAIL at fixed'; return False, rec

        rec['final'] = 'PASS'
        log(f'  ===== {name} 全流程 PASS =====')
        return True, rec
    finally:
        log('  释放写锁')
        eda_lock.release()

def wait_eda(max_sec=180):
    """等待 EDA 窗口重连(桥接瞬断恢复)。"""
    t0 = time.time()
    while time.time() - t0 < max_sec:
        ok, _ = bridge_health()
        if ok:
            return True
        log(f'    [等待EDA重连 {int(time.time()-t0)}s]')
        time.sleep(5)
    return False

def resume_verify(b):
    """apply 已成功保存但后续重导出因 EDA 瞬断失败时, 重连后仅续做验证, 不覆盖 before 备份。"""
    name, uuid = b['name'], b['uuid']
    applied = grp_applied(b['group'])
    after_p = os.path.join(applied, f'{name}_after.json')
    result_p = os.path.join(applied, f'{name}_result.json')
    rec = json.load(open(result_p, encoding='utf-8'))
    log(f'\n########## RESUME {name} (uuid={uuid}) ##########')
    if not wait_eda():
        rec['final'] = 'FAIL: EDA未重连'; json.dump(rec, open(result_p,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
        return False, rec
    log('[2] 写锁 acquire')
    rc = eda_lock.acquire(900)
    if rc != 0:
        rec['final'] = 'FAIL at lock(resume)'; return False, rec
    try:
        info = {}
        for attempt in range(6):
            ok, info = open_and_verify(uuid)
            log(f'    open(try{attempt+1})={ok} {info}')
            if not ok:
                wait_eda(); continue
            ok, info = export_dump(uuid, after_p)
            log(f'    after(try{attempt+1})={ok} {info}')
            if ok:
                break
            wait_eda()
        else:
            rec['final'] = 'FAIL at after(resume)'; return False, rec
        rec['steps']['after'] = {'ok': True, 'info': info, 'path': after_p, 'resumed': True}
        after = json.load(open(after_p, encoding='utf-8'))
        board = json.load(open(b['board'], encoding='utf-8'))
        layout = json.load(open(b['layout'], encoding='utf-8'))
        rb = readback_check(after, layout)
        log(f'[6b] 回读不符={len(rb)} {rb[:8]}')
        rec['steps']['readback'] = {'ok': not rb, 'bad': rb[:30]}
        if rb:
            rec['final'] = 'FAIL at readback(resume)'; return False, rec
        rc1, o1 = pycheck(VERIFY, after_p, b['board'])
        log(f'[7] verify_led rc={rc1}\n{o1.strip()}')
        rec['steps']['verify_led'] = {'rc': rc1, 'out': o1.strip()}
        if rc1 != 0:
            rec['final'] = 'FAIL at verify_led(resume)'; return False, rec
        rc2, o2 = pycheck(STRICT, after_p)
        log(f'[8] strict rc={rc2}\n{o2.strip()}')
        rec['steps']['strict'] = {'rc': rc2, 'out': o2.strip()}
        if rc2 != 0:
            rec['final'] = 'FAIL at strict(resume)'; return False, rec
        ok3, i3, o3 = drc_check(uuid)
        log(f'[9] drc ok={ok3} clearance={i3.get("clearance")}\n{o3}')
        rec['steps']['drc'] = {'ok': ok3, 'info': i3, 'output': o3}
        if not ok3:
            rec['final'] = 'FAIL at drc(resume)'; return False, rec
        ferrs, fsnap = fixed_check(after, board)
        log(f'[10] 固定对象差异={len(ferrs)} {ferrs}')
        rec['steps']['fixed'] = {'ok': not ferrs, 'errs': ferrs, 'snapshot': fsnap}
        if ferrs:
            rec['final'] = 'FAIL at fixed(resume)'; return False, rec
        rec['final'] = 'PASS'
        rec['resumed_after_eda_disconnect'] = True
        log(f'  ===== {name} RESUME 全流程 PASS =====')
        return True, rec
    finally:
        log('  释放写锁')
        eda_lock.release()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--board', choices=[b['name'] for b in BOARDS])
    ap.add_argument('--resume-verify', action='store_true', help='apply已保存但验证因EDA瞬断中断时续做验证')
    args = ap.parse_args()
    if args.resume_verify:
        sel = [b for b in BOARDS if b['name'] == args.board]
        if not sel:
            ap.error('--resume-verify 需配合 --board')
        ok, rec = resume_verify(sel[0])
        rp = os.path.join(grp_applied(sel[0]['group']), f"{sel[0]['name']}_result.json")
        json.dump(rec, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log(f'  结果落盘: {rp}')
        sys.exit(0 if ok else 1)
    sel = BOARDS if args.all else ([b for b in BOARDS if b['name'] == args.board] if args.board else [])
    if not sel:
        ap.error('specify --all or --board')
    allok = True
    for b in sel:
        ok, rec = process_board(b)
        rp = os.path.join(grp_applied(b['group']), f"{b['name']}_result.json")
        json.dump(rec, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log(f'  结果落盘: {rp}')
        if not ok:
            allok = False
            log(f'\n*** {b["name"]} FAIL ({rec.get("final")}) — 已回滚该板并停止后续 ***')
            break
    log(f'\n===== 总体: {"全部PASS" if allok else "存在FAIL(已停)"} =====')
    sys.exit(0 if allok else 1)

if __name__ == '__main__':
    main()
