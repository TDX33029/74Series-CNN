#!/usr/bin/env python3
"""B06/B07 共5板 完整A+B布局 应用到EDA 串行编排。

铁律: 独占EDA(49620)不得并发; apply_xy 同时 setState_X/Y/Rotation/Layer;
验证用从EDA重导出 _after.json; 真DRC(Clearance=0)为最终判据; 桥接瞬断重试。

每板串行: health -> 写锁(全程持有) -> openDocument校验uuid -> 备份before ->
apply_xy -> 重导出after -> verify_led_layout(after,board) -> strict_check_all(after)
-> eda_drc(Clearance=0) -> 固定对象核对(板框polygon+J)。任一FAIL则回滚该板并停下。
"""
import sys, os, json, time, subprocess, datetime, re
# 强制 stdout UTF-8: GBK 控制台遇到 after 导出瞬断的替换字符会抛 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 工程根
TOOLS = os.path.join(BASE, 'tools')
sys.path.insert(0, TOOLS)
import eda_lock  # noqa: E402
from bridge_run import run  # noqa: E402

B06 = os.path.join(TOOLS, 'B06_batch')
B07 = os.path.join(TOOLS, 'B07_batch')
B08 = os.path.join(TOOLS, 'B08_batch')
LT = os.path.join(TOOLS, 'layout_tools')

PY = sys.executable
ENV = dict(os.environ)
ENV['PYTHONIOENCODING'] = 'utf-8'

# (板名, uuid, 组batch目录)
BOARDS = [
    ('B08-4_FC1', 'bee5fd029b4385d7', B08),
]

APPLY   = os.path.join(LT, 'apply_xy.py')
EXPORT  = os.path.join(LT, 'export_board.py')
VERIFY  = os.path.join(LT, 'verify_led_layout.py')
STRICT  = os.path.join(LT, 'strict_check_all.py')
DRC     = os.path.join(TOOLS, 'eda_drc.py')

HEALTH_JS = open(os.path.join(B06, 'health.js'), encoding='utf-8').read()
OPEN_JS   = open(os.path.join(B06, 'open_doc.js'), encoding='utf-8').read()

RETRY_WAIT = 12
MAX_RETRY = 3
SUMMARY = []
LOG = os.path.join(TOOLS, 'apply_b08_4.log')


def log(msg):
    line = '[%s] %s' % (datetime.datetime.now().isoformat(timespec='seconds'), msg)
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def sub(cmd, label, retry=True, is_drc=False, timeout=300):
    """运行子进程。返回 (ok, stdout_text, returncode)。桥接瞬断可重试。"""
    last_out = ''
    for i in range(1, (MAX_RETRY if retry else 1) + 1):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace',
                               timeout=timeout, env=ENV)
        except subprocess.TimeoutExpired as e:
            last_out = 'TIMEOUT ' + str(e)
            log('%s 尝试%d: TIMEOUT' % (label, i))
            if i < MAX_RETRY and retry:
                time.sleep(RETRY_WAIT); continue
            return False, last_out, -1
        out = (r.stdout or '') + (('\n--- stderr ---\n' + r.stderr) if r.stderr else '')
        last_out = out
        log('%s 尝试%d rc=%d :: %s' % (label, i, r.returncode, out.strip()[:400]))
        if r.returncode == 0:
            return True, out, r.returncode
        # DRC: rc=1 且含桥接ERROR 才重试; 若为 Clearance 真FAIL 不重试
        if is_drc and 'FAIL: Clearance' not in out:
            if i < MAX_RETRY:
                time.sleep(RETRY_WAIT); continue
        elif retry and i < MAX_RETRY:
            time.sleep(RETRY_WAIT); continue
        return False, out, r.returncode
    return False, last_out, -1


def bridge_retry(label, js):
    """直接跑JS(用于health/openDocument)，带瞬断重试。返回 (ok, parsed_dict_or_None, raw)."""
    for i in range(1, MAX_RETRY + 1):
        res, err = run(js, timeout=90)
        if not err and res:
            try:
                d = json.loads(res) if isinstance(res, str) else res
            except Exception:
                d = None
            log('%s 尝试%d: OK' % (label, i))
            return True, d, res
        log('%s 尝试%d: FAIL err=%s' % (label, i, str(err)[:200]))
        if i < MAX_RETRY:
            time.sleep(RETRY_WAIT)
    return False, None, err or ''


def fixed_check(before, after):
    """板框polygon + J 固定对象核对。返回错误列表。"""
    errs = []
    bp = [o.get('polygon') for o in before.get('outline', [])]
    ap = [o.get('polygon') for o in after.get('outline', [])]
    if bp != ap:
        errs.append('板框polygon变动: before=%s after=%s' % (bp, ap))
    bj = {c['des']: c for c in before.get('comps', [])
          if c.get('des', '').startswith('J') and not c.get('des', '').startswith('LED')}
    aj = {c['des']: c for c in after.get('comps', [])
          if c.get('des', '').startswith('J') and not c.get('des', '').startswith('LED')}
    if set(bj) != set(aj):
        errs.append('J集合变动: before=%s after=%s' % (sorted(bj), sorted(aj)))
    for des in sorted(set(bj) & set(aj)):
        for k in ('x', 'y', 'rot', 'layer'):
            try:
                if abs(float(bj[des].get(k, 0)) - float(aj[des].get(k, 0))) > 0.01:
                    errs.append('J %s %s变动: %s -> %s' % (des, k, bj[des].get(k), aj[des].get(k)))
            except (TypeError, ValueError):
                errs.append('J %s %s不可比' % (des, k))
    return errs


def export(uuid, outf, label):
    ok, out, _ = sub([PY, '-I', EXPORT, uuid, outf], label, retry=True)
    if not ok or not os.path.exists(outf):
        return False, out
    d = json.load(open(outf, encoding='utf-8'))
    if d.get('doc', {}).get('uuid') != uuid:
        return False, 'export uuid mismatch: %s' % d.get('doc', {}).get('uuid')
    return True, out


def drc(uuid, board, applied):
    ok, out, rc = sub([PY, '-I', DRC, uuid], '%s DRC' % board,
                      retry=True, is_drc=True, timeout=300)
    open(os.path.join(applied, '%s_drc.txt' % board), 'w', encoding='utf-8').write(out)
    m = re.search(r'Clearance Error:\s*(\d+)', out)
    if m:
        clear_n = int(m.group(1))
    elif rc == 0 and 'PASS:' in out:
        # eda_drc.py 只在错误类别存在时打印该行; 无 Clearance 行且 PASS => Clearance=0
        clear_n = 0
    else:
        clear_n = None
    return ok, clear_n, out


def rollback(board, uuid, before_path, applied):
    """失败回滚: 按before全器件坐标/rot/layer还原, 重导出核对, DRC确认Clearance=0。"""
    log('!! %s 开始回滚' % board)
    before = json.load(open(before_path, encoding='utf-8'))
    rb = {}
    for c in before.get('comps', []):
        des = c.get('des')
        if not des:
            continue
        rb[des] = {'x': c['x'], 'y': c['y'], 'rot': c.get('rot', 90), 'layer': c.get('layer', 1)}
    rbl = os.path.join(applied, '%s_rollback_layout.json' % board)
    json.dump(rb, open(rbl, 'w', encoding='utf-8'), ensure_ascii=False)
    ok, out, _ = sub([PY, '-I', APPLY, uuid, rbl,
                      os.path.join(applied, '%s_rollback_result.json' % board)],
                     '%s 回滚apply' % board, retry=True)
    if not ok:
        log('!! %s 回滚apply失败: %s' % (board, out[:300]))
    ok2, out2 = export(uuid, os.path.join(applied, '%s_rolledback.json' % board),
                       '%s 回滚后导出' % board)
    diff = []
    if ok2:
        after = json.load(open(os.path.join(applied, '%s_rolledback.json' % board), encoding='utf-8'))
        diff = fixed_check(before, after)
        for des, p in rb.items():
            c = next((x for x in after.get('comps', []) if x.get('des') == des), None)
            if not c:
                diff.append('缺器件 %s' % des); continue
            for k in ('x', 'y', 'rot', 'layer'):
                if abs(float(c.get(k, 0)) - float(p[k])) > 0.01:
                    diff.append('%s %s %s!=%s' % (des, k, c.get(k), p[k]))
    json.dump({'apply_ok': ok, 'export_ok': ok2, 'diff_count': len(diff), 'diff': diff[:50]},
              open(os.path.join(applied, '%s_rollback_check.json' % board), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
    okd, clear_n, outd = drc(uuid, board, applied)
    log('!! %s 回滚后 DRC Clearance=%s  diff=%d  apply_ok=%s export_ok=%s' %
        (board, clear_n, len(diff), ok, ok2))
    return {'diff_count': len(diff), 'drc_clearance': clear_n, 'drc_ok': okd}


def process_board(board, uuid, batch):
    applied = os.path.join(batch, 'applied')
    plan = os.path.join(batch, 'plans', board, 'layout.json')
    boardjson = os.path.join(batch, 'data', '%s_board.json' % board)
    before_path = os.path.join(applied, '%s_before.json' % board)
    after_path = os.path.join(applied, '%s_after.json' % board)
    os.makedirs(applied, exist_ok=True)
    log('===== 开始 %s uuid=%s =====' % (board, uuid))
    rec = {'board': board, 'uuid': uuid}

    # 1 health
    ok, d, raw = bridge_retry('health', HEALTH_JS)
    okh = ok and isinstance(d, dict) and d.get('edaConnected') is True
    log('%s health: %s' % (board, 'PASS' if okh else 'FAIL'))
    if not okh:
        rec.update(result='FAIL', stage='health', detail=raw); return rec, False

    # 2 openDocument + uuid校验
    ok, d, raw = bridge_retry('openDocument', OPEN_JS.replace('__UUID__', uuid))
    oku = ok and isinstance(d, dict) and d.get('uuidMatch') is True and not d.get('error')
    log('%s openDocument/uuid: %s %s' % (board, 'PASS' if oku else 'FAIL', raw[:200]))
    if not oku:
        rec.update(result='FAIL', stage='openDocument', detail=raw); return rec, False

    # 3 备份before(已存在则复用原始基线,不覆盖——当前EDA是上一版v2态,重新导出会污染基线)
    if os.path.exists(before_path):
        before = json.load(open(before_path, encoding='utf-8'))
        log('%s before复用原始基线(不覆盖): comps=%d' % (board, len(before.get('comps', []))))
    else:
        ok, out = export(uuid, before_path, '%s 备份before' % board)
        log('%s before备份: %s' % (board, 'PASS' if ok else 'FAIL'))
        if not ok:
            rec.update(result='FAIL', stage='before', detail=out); return rec, False
        before = json.load(open(before_path, encoding='utf-8'))

    # 4 apply_xy
    ok, out, _ = sub([PY, '-I', APPLY, uuid, plan,
                      os.path.join(applied, '%s_apply_result.json' % board)],
                     '%s apply_xy' % board, retry=True)
    log('%s apply_xy: %s' % (board, 'PASS' if ok else 'FAIL'))
    if not ok:
        rec.update(result='FAIL', stage='apply', detail=out); return rec, False
    ar = json.load(open(os.path.join(applied, '%s_apply_result.json' % board), encoding='utf-8'))
    devs = [abs(v['ax'] - v['tx']) for v in ar.get('verify', []) if v.get('ax') is not None]
    devs += [abs(v['ay'] - v['ty']) for v in ar.get('verify', []) if v.get('ay') is not None]
    rec['apply'] = {'applied': ar.get('applied'), 'missing': ar.get('missing'),
                    'saved': ar.get('saved'), 'max_readback_dev_mil': round(max(devs), 3) if devs else 0}

    # 5 重导出after
    ok, out = export(uuid, after_path, '%s 重导出after' % board)
    log('%s after重导出: %s' % (board, 'PASS' if ok else 'FAIL'))
    if not ok:
        rec.update(result='FAIL', stage='after', detail=out); return rec, False

    # 6 verify_led_layout(after, board)
    ok, out, _ = sub([PY, '-I', VERIFY, after_path, boardjson],
                     '%s verify_led_layout' % board, retry=False)
    rec['verify_led'] = 'PASS' if ok else 'FAIL'
    log('%s verify_led_layout: %s' % (board, rec['verify_led']))
    if not ok:
        rec.update(result='FAIL', stage='verify_led_layout', detail=out); return rec, False

    # 7 strict_check_all(after)
    ok, out, _ = sub([PY, '-I', STRICT, after_path],
                     '%s strict_check_all' % board, retry=False)
    rec['strict_check'] = 'PASS' if ok else 'FAIL'
    log('%s strict_check_all: %s' % (board, rec['strict_check']))
    if not ok:
        rec.update(result='FAIL', stage='strict_check_all', detail=out); return rec, False

    # 8 真DRC (Clearance=0 最终判据)
    okd, clear_n, outd = drc(uuid, board, applied)
    rec['drc'] = {'clearance': clear_n, 'pass': okd and clear_n == 0}
    log('%s 真DRC Clearance=%s pass=%s' % (board, clear_n, rec['drc']['pass']))
    if not (okd and clear_n == 0):
        rec.update(result='FAIL', stage='drc', detail=outd[-1500:]); return rec, False

    # 9 固定对象核对(板框polygon + J)
    after = json.load(open(after_path, encoding='utf-8'))
    ferrs = fixed_check(before, after)
    rec['fixed'] = {'pass': len(ferrs) == 0, 'errors': ferrs[:20]}
    json.dump(rec['fixed'], open(os.path.join(applied, '%s_fixed_check.json' % board), 'w',
                                 encoding='utf-8'), ensure_ascii=False, indent=2)
    log('%s 固定对象核对: %s' % (board, 'PASS' if not ferrs else 'FAIL ' + str(ferrs[:3])))
    if ferrs:
        rec.update(result='FAIL', stage='fixed', detail=ferrs); return rec, False

    rec['result'] = 'PASS'
    log('===== %s 全部PASS =====' % board)
    return rec, True


def main():
    open(LOG, 'w', encoding='utf-8').close()
    log('=== B08-4 单板应用开始, 申请EDA写锁(全程独占) ===')
    rc = eda_lock.acquire(timeout=600)
    if rc != 0:
        log('!! 写锁申请失败 rc=%d, 停止' % rc)
        print('LOCK_ACQUIRE_FAILED'); sys.exit(2)
    log('写锁已获取(全程持有)')
    stopped = False
    try:
        for board, uuid, batch in BOARDS:
            rec, ok = process_board(board, uuid, batch)
            SUMMARY.append(rec)
            if not ok:
                applied = os.path.join(batch, 'applied')
                rb = rollback(board, uuid,
                              os.path.join(applied, '%s_before.json' % board), applied)
                rec['rollback'] = rb
                open(os.path.join(applied, '%s_FAILURE_RECORD.md' % board), 'w',
                     encoding='utf-8').write(
                    '# %s 阶段3应用失败记录\n\n'
                    '- 失败阶段: %s\n- 时间: %s\n- 详情: %s\n'
                    '- 已回滚到before基线: diff=%d, 回滚后DRC Clearance=%s\n'
                    % (board, rec.get('stage'), datetime.datetime.now().isoformat(timespec='seconds'),
                       str(rec.get('detail'))[:2000], rb['diff_count'], rb['drc_clearance']))
                log('!! %s 失败已回滚, 停止后续板。失败阶段=%s' % (board, rec.get('stage')))
                stopped = True
                break
    finally:
        eda_lock.release()
        log('写锁已释放')

    json.dump(SUMMARY, open(os.path.join(TOOLS, 'apply_b08_4_summary.json'), 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=2)
    log('=== 汇总写入 apply_b06_b07_5boards_summary.json; stopped=%s ===' % stopped)
    print('\n===== FINAL SUMMARY =====')
    for r in SUMMARY:
        print(json.dumps(r, ensure_ascii=False)[:600])
    sys.exit(1 if stopped else 0)


if __name__ == '__main__':
    main()
