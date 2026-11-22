#!/usr/bin/env python3
"""嘉立创EDA卡死检测与恢复（用户2026-11-22授权，老问题）。

用法:
  python tools/eda_recover.py --check          # 只检测,不动作
  python tools/eda_recover.py --recover        # 检测+若卡死则关进程重开+恢复工程
  python tools/eda_recover.py --force-recover  # 跳过检测,强制关进程重开

环境:
  EDA 主进程 lceda-pro.exe (C:\\Program Files\\lceda-pro\\lceda-pro.exe)
  连接器 easyeda.exe (勿误杀) - daemon 监听 60832-60841
  工程 74CNN-BRD, project-uuid 86c1d8c59be2462ebb49fab075a5c297

恢复步骤: 检测 → 尝试pcb save(尽力) → taskkill lceda-pro → 重启 → 等连接器 → project open → fresh dump验证
"""
import sys, os, subprocess, time, json, re, argparse
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

PROJECT = '74CNN-BRD'
PROJECT_UUID = '86c1d8c59be2462ebb49fab075a5c297'
EDA_EXE = r'C:\Program Files\lceda-pro\lceda-pro.exe'
DOC_UUID = None  # 恢复后由调用方指定要打开并验证的板;None=仅打开工程

def run(cmd, timeout=30, shell=False):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=timeout, shell=shell)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -99, 'TIMEOUT'
    except Exception as e:
        return -98, str(e)

def eda(args, timeout=30):
    return run(['easyeda'] + args, timeout=timeout)

def check_health():
    """返回 (ok, detail, window_ids)"""
    rc, out = eda(['health'], timeout=20)
    wins = []
    m = re.search(r'"windows"\s*:\s*\[(.*?)\]\s*,\s*"connectedAt"', out, re.S)
    if not m:
        m = re.search(r'"windows"\s*:\s*\[(.*?)\]', out, re.S)
    if m:
        wins = re.findall(r'"windowId"\s*:\s*"([^"]+)"', m.group(1))
    ok = bool(wins) and '"status": "found"' in out
    return ok, out[:200], wins

def check_doc_ls():
    rc, out = eda(['doc', 'ls', '--project', PROJECT], timeout=20)
    ok = 'no connected window' not in out.lower() and 'B0' in out
    return ok, out[:200]

def is_stuck():
    """两次检测都失败才判定卡死(避免假失败定律误判)"""
    h1, d1, w1 = check_health()
    if h1:
        return False, 'health ok windows=%s' % w1
    time.sleep(3)
    h2, d2, w2 = check_health()
    if h2:
        return False, 'health recovered windows=%s' % w2
    dl, dd = check_doc_ls()
    if dl:
        return False, 'doc ls ok (health transient)'
    return True, 'windows=[] health fail x2 + doc ls fail'

def list_procs():
    rc, out = run(['tasklist'], timeout=20)
    lines = [l for l in out.splitlines() if 'lceda-pro.exe' in l.lower()]
    return lines

def kill_eda():
    print('  closing lceda-pro.exe processes...')
    rc, out = run(['taskkill', '/F', '/IM', 'lceda-pro.exe'], timeout=30)
    print('   ', out.strip()[:300])
    time.sleep(3)
    return rc

def launch_eda():
    print('  launching', EDA_EXE)
    if not os.path.exists(EDA_EXE):
        print('   ERROR: EDA exe not found'); return False
    try:
        subprocess.Popen([EDA_EXE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('   launched')
        return True
    except Exception as e:
        print('   launch ERROR', e); return False

def wait_connector(timeout=120):
    print('  waiting for connector (max %ss)...' % timeout)
    t0 = time.time()
    while time.time() - t0 < timeout:
        ok, detail, wins = check_health()
        if ok:
            print('   connector up, windows=%s' % wins)
            return wins
        time.sleep(5)
    print('   TIMEOUT waiting connector'); return []

def open_project(window_id):
    print('  opening project', PROJECT)
    cmd = ['easyeda', 'project', 'open', '--window', window_id,
           '--project-uuid', PROJECT_UUID, '--allow-discard-unsaved']
    with open(os.devnull, 'w') as dn:
        rc, out = run(cmd, timeout=60)
    ok = '"opened": true' in out or '"opened":true' in out
    print('   project open', 'OK' if ok else 'FAIL', out[:200])
    return ok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--recover', action='store_true')
    ap.add_argument('--force-recover', action='store_true')
    ap.add_argument('--doc', default=None, help='恢复后要fresh dump验证的板uuid')
    args = ap.parse_args()
    doc = args.doc or DOC_UUID

    print('=== EDA 卡死检测 ===')
    stuck, detail = is_stuck() if not args.force_recover else (True, 'force-recover')
    print('判定:', '卡死' if stuck else '正常', '-', detail)
    print('当前 lceda-pro 进程数:', len(list_procs()))

    if args.check:
        sys.exit(0 if not stuck else 1)
    if not args.recover and not args.force_recover:
        print('（仅检测模式；加 --recover 执行恢复）'); sys.exit(0)
    if not stuck and not args.force_recover:
        print('EDA 未卡死,不执行恢复'); sys.exit(0)

    print('\n=== 执行恢复 ===')
    # 尽力保存(卡死时大概率失败,不影响后续)
    print('  尝试 pcb save (best-effort)...')
    eda(['pcb', 'save', '--project', PROJECT], timeout=15)
    kill_eda()
    if not launch_eda():
        sys.exit(2)
    wins = wait_connector()
    if not wins:
        print('连接器未恢复,请人工检查 EDA 窗口'); sys.exit(3)
    open_project(wins[0])
    time.sleep(3)
    ok, dd = check_doc_ls()
    print('doc ls:', 'OK' if ok else 'FAIL', dd)
    if doc:
        print('  fresh dump 验证板', doc)
        rc, out = eda(['pcb', 'dump', '--include-copper',
                       '--out', 'tools/route_b01/recovered_%s.json' % doc[:8],
                       '--project', PROJECT, '--doc', doc], timeout=60)
        print('   ', out[:200])
    print('\n=== 恢复完成 ===')

if __name__ == '__main__':
    main()
