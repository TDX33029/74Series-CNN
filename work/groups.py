#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05~B10 共用：工程/文档映射 + 带看门狗的 EDA 调用。

映射唯一来源：.work/auth/split_projects.json 的 boards[板名] = {s, p, pg}
    pg = 原理图页 uuid（sch netlist --doc / doc switch 用）
    p  = PCB 文档 uuid（pcb list --doc 用）

看门狗（用户要求：不许卡死等死）：
  * 调用前先 health；没有窗口 → `eda_recover --force-recover` + 重新打开工程
  * 失败带 DISPATCH_FAILED / got no answer / no active document / STALE_WINDOW /
    AMBIGUOUS_WINDOW / connector did not respond → 恢复后重试，最多 3 轮
  * 单次调用硬超时，超时即恢复，绝不无限等
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
RECOVER = os.path.join(ROOT, 'tools/eda_recover.py')

POWER = {'GND', '+5V', '+VLED'}
SHORT = {'B05A_POOL1': 'B05A', 'B06A_CONV2': 'B06A', 'B07A_POOL2': 'B07A',
         'B08A_FC1': 'B08A', 'B09A_FC2': 'B09A', 'B10A_ARGMAX': 'B10A'}
ORDER = ['B05A_POOL1', 'B06A_CONV2', 'B07A_POOL2', 'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']
TODO = ['B06A_CONV2', 'B07A_POOL2', 'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']

_PROJ = {}


def lock(tag='eda', timeout=7200):
    """单写锁（AGENTS.md E6）：所有碰 EDA 的脚本都从这里拿。"""
    sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
    from edalock import eda_lock
    return eda_lock(timeout=timeout, tag=tag)


def log(msg):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), msg), flush=True)


def meta(group):
    if not _PROJ:
        d = json.load(open(os.path.join(AUTH, 'split_projects.json'), encoding='utf-8'))
        for k, v in d.items():
            boards = {}
            for name, b in (v.get('boards') or {}).items():
                try:
                    no = int(name.split('-')[1].split('_')[0])
                except Exception:
                    continue
                boards[no] = {'name': name, 'sch': b.get('pg'), 'pcb': b.get('p')}
            _PROJ[k] = {'uuid': v['uuid'], 'boards': boards}
    return _PROJ[group]


def proj_of(group):
    return meta(group)['uuid']


def docs(group):
    """{板号: {'name','sch','pcb'}}"""
    return meta(group)['boards']


# ------------------------------------------------------------- CLI + 看门狗
def _raw(args, timeout=300):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'
    except Exception as e:
        return 125, str(e)


def jl(txt):
    i = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not i:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(i):])[0]
    except Exception:
        return None


def windows():
    rc, txt = _raw(['health'], 180)
    d = jl(txt) or {}
    return ((d.get('found') or {}).get('raw') or {}).get('windows') or []


def known_projects():
    """本批工程的 uuid 集合。EDA 里同时开着用户的 BM1746N1，
    任何情况下都不许把命令发到那个窗口（AGENTS.md D5）。"""
    meta(ORDER[0])
    return {v['uuid'] for v in _PROJ.values()}


def win_for(proj):
    ws = windows()
    for w in ws:
        if (w.get('context') or {}).get('projectUuid') == proj:
            return w['windowId']
    # 兜底只许落到「本批工程」的窗口，绝不允许落到用户的 BM1746N1
    ks = known_projects()
    for w in ws:
        if (w.get('context') or {}).get('projectUuid') in ks:
            return w['windowId']
    return None


_last_recover = {'t': 0.0}


def _ready(timeout=20):
    """EDA 起来后会先注册窗口、再加载页面；窗口出现 ≠ 可用。
    必须 `doc ls` 真返回才算出活（否则会出现「重启→窗口一闪→再重启」的死循环）。
    ⚠ 探测超时必须短：EDA 假死时每次探测会吃满超时，长超时会让等待循环
    变成小时级（2026-12-05 实测）。
    ⚠ 两个窗口同时连着时，不带 --window 的 `doc ls` 直接报歧义 → 必须显式指定，
    且只在本批工程的窗口上探测（绝不打用户 BM1746N1 那个窗口）。"""
    ws = windows()
    if not ws:
        return False
    try:
        ks = known_projects()
    except Exception:
        ks = set()
    pick = [w for w in ws if (w.get('context') or {}).get('projectUuid') in ks] or ws
    rc, txt = _raw(['doc', 'ls', '--window', pick[0]['windowId']], timeout)
    return rc == 0


def _doc_ready(timeout=45):
    """更严的就绪判据：真做一次文档级读取（`doc ready`）。
    实测 daemon 刚重启时 `doc ls` 已经成功，但 `pcb save` / `doc open`
    全部 `connector did not respond`，于是写板一进去就 0 秒失败，
    又触发下一轮重启 —— 死循环就是这么来的。"""
    ws = windows()
    try:
        ks = known_projects()
    except Exception:
        ks = set()
    pick = [w for w in ws if (w.get('context') or {}).get('projectUuid') in ks] or ws
    if not pick:
        return False
    rc, txt = _raw(['doc', 'ready', '--window', pick[0]['windowId']], timeout)
    if rc == 0 and 'is readable' in txt:
        return True
    # 窗口里没有活动文档时 `doc ready` 会说 "No active document"，
    # 这不代表连接器坏 —— 这时 project info 仍然返回上下文，写板会自己 doc open。
    rc2, txt2 = _raw(['project', 'info', '--window', pick[0]['windowId']], timeout)
    return rc2 == 0 and 'projectUuid' in txt2


def daemon_restart():
    """只重启 CLI daemon（easyeda.exe），**不动 lceda-pro 应用**。

    2026-12-05 实测：`ACTION_BUSY: a write/document transition is being verified
    on this window` 这个僵死状态是 daemon 侧的，`daemon restart` 之后立刻恢复
    （同一窗口、同一文档、seq 不变）。而 lceda-pro 里同时开着用户的 BM1746N1
    （MainWindowTitle 实测），杀应用等于杀用户的工作，绝对不许。"""
    log('  !! 重启 CLI daemon（不动 EDA 应用）')
    try:
        subprocess.run(['easyeda', 'daemon', 'stop'], capture_output=True, text=True,
                       timeout=120, env=ENV)
    except Exception as e:
        log('     daemon stop 异常 %s' % e)
    try:
        subprocess.Popen(['easyeda', 'daemon', 'start'], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=ENV)
    except Exception as e:
        log('     daemon start 异常 %s' % e)
    t0 = time.time()
    while time.time() - t0 < 180:
        time.sleep(4)
        ws = windows()
        if ws and _doc_ready(45):
            log('     daemon 已恢复且文档可读（%.0fs，窗口 %d 个）'
                % (time.time() - t0, len(ws)))
            return True
    return False


def focus_window(title_prefix):
    """把「我们自己的」EDA 窗口提到前台（按窗口标题前缀匹配，绝不碰用户的窗口）。

    为什么需要：连接器自己说得很清楚——后台窗口的 handler 会 wedge
    （"bring the EasyEDA window to the FOREGROUND (background windows are where
    handlers wedge)"）。实测 ACTION_BUSY 那段时间我们的窗口被用户窗口完全遮住。
    只在恢复流程里调用，避免反复抢焦点打扰用户。"""
    ps = (
        "Add-Type @'\n"
        "using System;using System.Text;using System.Runtime.InteropServices;\n"
        "public class FWin{\n"
        " [DllImport(\"user32.dll\")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);\n"
        " [DllImport(\"user32.dll\")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);\n"
        " [DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr h);\n"
        " [DllImport(\"user32.dll\")] public static extern bool BringWindowToTop(IntPtr h);\n"
        " [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int c);\n"
        " public delegate bool EnumProc(IntPtr h, IntPtr l);\n}\n"
        "'@\n"
        "$script:t=[IntPtr]::Zero\n"
        "$cb=[FWin+EnumProc]{ param($h,$l)\n"
        "  $sb=New-Object System.Text.StringBuilder 300\n"
        "  [void][FWin]::GetWindowText($h,$sb,300)\n"
        "  if($sb.ToString() -like '%s*'){ $script:t=$h }\n"
        "  return $true }\n"
        "[void][FWin]::EnumWindows($cb,[IntPtr]::Zero)\n"
        "if($script:t -ne [IntPtr]::Zero){\n"
        "  [void][FWin]::ShowWindow($script:t,9)\n"
        "  [void][FWin]::BringWindowToTop($script:t)\n"
        "  'ok=' + [FWin]::SetForegroundWindow($script:t)\n"
        "} else { 'not found' }\n"
    ) % title_prefix
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=60)
        out = (r.stdout or '').strip()
        log('     前置窗口 %s -> %s' % (title_prefix, out[:40]))
        return 'ok=True' in out
    except Exception as e:
        log('     前置窗口失败 %s' % e)
        return False


def recover(reason=''):
    """僵死恢复：先重启 daemon，再把我们的窗口提到前台；
    只有连窗口都没有了才考虑重开 EDA 应用。"""
    if time.time() - _last_recover['t'] < 180:
        t0 = time.time()
        while time.time() - t0 < 300:
            time.sleep(5)
            if _ready():
                return True
        return False
    _last_recover['t'] = time.time()
    log('  !! 看门狗：EDA 无响应 %s' % reason)
    if daemon_restart():
        # daemon 起来还不够：后台窗口的 handler 会 wedge，实测要前台
        try:
            ws = windows()
            ks = known_projects()
            mine = [w for w in ws if (w.get('context') or {}).get('projectUuid') in ks]
            if mine:
                focus_window((mine[0].get('context') or {}).get('projectName') or 'B06R')
        except Exception:
            pass
        time.sleep(10)
        if _doc_ready(45):
            return True
        return False
    log('     !! daemon 重启后仍不可用；**绝不杀 lceda-pro**（里面有用户工程），交给调用方等待')
    log('     !! 恢复后仍不可用')
    return False


HARDBAD = ('DISPATCH_FAILED', 'got no answer', 'connector did not', 'context deadline')


def current_projects():
    return {(w.get('context') or {}).get('projectUuid') for w in windows()}


def _my_project_now():
    """**我们那个窗口**当前停在哪个工程。必须按窗口筛，不能看全部。

    2026-12-05 事故：`ensure_project` 用 `current_projects()`（= 所有窗口的并集）
    判断「工程已打开」。用户窗口 BM1746N1 一直在，而残留注册项会让并集里也出现
    目标 uuid ⇒ 目标其实**没切过去**时被误判成「已打开」直接返回，
    接下来 `doc open` 必然报 `no document named or with uuid`
    （B06A_CONV2_b4 就这么白跑一次）。
    """
    pin = os.environ.get('EDA_WINDOW', '').strip()
    for w in windows():
        c = w.get('context') or {}
        if pin and w.get('windowId') == pin:
            return c.get('projectUuid')
        if not pin and (c.get('projectName') or '') != 'BM1746N1':
            return c.get('projectUuid')
    return None


def ensure_project(proj, tries=3):
    """开工程。工程没开是软失败：先直接重试，别一上来就重启 EDA（否则死循环）。

    已经开着的工程直接返回：对已打开的工程再发 project.open，官方 API 会
    返回 false（"already open"），被当成失败白白重试/重启。
    """
    if _my_project_now() == proj:
        return win_for(proj)
    last = ''
    for i in range(tries):
        w = win_for(proj)
        if not w:
            log('     没有 EDA 窗口，尝试恢复')
            recover('no window')
            continue
        rc, txt = _raw(['project', 'open', '--project-uuid', proj,
                        '--allow-discard-unsaved', '--skip-version-check',
                        '--window', w], 1500)
        last = txt
        if rc == 0:
            return w
        # `returned false` 有两种可能：真已打开，或根本没开成。
        # 必须回读**我们那个窗口**的当前工程再判断（K102）。
        if 'returned false' in txt:
            time.sleep(2)
            if _my_project_now() == proj:
                log('     project open 返回 false，但工程确实已打开，继续')
                return win_for(proj)
            log('     project open 返回 false 且当前工程不是目标，重试')
        if any(k in txt for k in HARDBAD) or rc == 124:
            recover('project open hard-fail')
        elif 'being verified' in txt or 'write path' in txt:
            # 上次写/切页被中断，引擎里还挂着一次 transition 的回读；
            # 立刻重试没用，要等它自己结算（实测 30~120 s），结了就好了。
            log('     引擎正在结算上次写入，等 45s')
            time.sleep(45)
        else:
            log('     project open 失败(rc=%d)，重试: %s' % (rc, txt.strip()[-140:]))
            time.sleep(3)
    raise RuntimeError('无法打开工程 %s: %s' % (proj, last.strip()[-200:]))


def call(proj, args, timeout=900, tries=3):
    """带看门狗的 CLI 调用；args 不含 --window。

    重试顺序（省时间、少重启）：
      1) 直接重试（先把工程/文档重新开好）
      2) 仍失败且属硬故障（DISPATCH_FAILED/超时）→ 重启 EDA 再试
    """
    last = ''
    for i in range(tries):
        w = win_for(proj) or ensure_project(proj)
        rc, txt = _raw(list(args) + ['--window', w], timeout)
        last = txt
        if rc == 0:
            return rc, txt
        bad = any(k in txt for k in ('no active document', 'STALE_WINDOW',
                                     'AMBIGUOUS_WINDOW', 'being verified', 'write path')) \
            or any(k in txt for k in HARDBAD) or rc == 124
        if not bad:
            time.sleep(2)
            continue
        log('  !! 调用失败(rc=%d)，重试 %d/%d: %s' % (rc, i + 1, tries, txt.strip()[-140:]))
        hard = any(k in txt for k in HARDBAD) or rc == 124
        if hard:
            recover()
        try:
            ensure_project(proj)
            # EDA 重启后没有任何文档打开，`doc reload/save/...` 会报
            # "no active document" —— 必须先把目标页开回来（K79）。
            doc = doc_of(args)
            if doc:
                w2 = win_for(proj)
                rc2, t2 = _raw(['doc', 'open', doc, '--project', proj, '--window', w2], 900)
                if rc2 != 0:
                    log('     doc open 失败: %s' % t2.strip()[-120:])
        except Exception as e:
            log('     重开工程失败 %s' % e)
    return 1, last


def doc_of(args):
    """从参数里取 --doc 的值。"""
    a = list(args)
    for i, x in enumerate(a):
        if x == '--doc' and i + 1 < len(a):
            return a[i + 1]
    return ''


def switch(proj, doc, timeout=900):
    return call(proj, ['doc', 'switch', doc], timeout)


# ------------------------------------------------------------- 官方桥
def bridge(proj):
    sys.path.insert(0, os.path.join(ROOT, 'tools/split_rebuild_20261126/reconcile'))
    import render_group as R
    e = R.Eda(proj)
    e.win = e.find()
    return e if e.win else None


# ------------------------------------------------------------- 数据结构
def build(group):
    return json.load(open(os.path.join(AUTH, group + '_build.json'), encoding='utf-8'))


def target(group):
    """{板号(str): {Jx: {pin: net}}}，唯一来源 = connmap 文件（几何分配结果）。"""
    out = {}
    for no in docs(group):
        cm = load_connmap(group, no)
        if not cm:
            continue
        m = {}
        for face in ('f1', 'f2'):
            for d, pins in (cm.get(face) or {}).items():
                m[d] = {str(k): (v or '') for k, v in pins.items()}
        out[str(no)] = m
    return out


def load_connmap(group, no):
    p = os.path.join(AUTH, '%s_connmap_b%s.json' % (group, no))
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def pads_table(group, out_path, boards=None):
    """现场生成 {board:[{designator,layer,pads:[{padNumber,x,y}]}]}"""
    proj = proj_of(group)
    ensure_project(proj)
    ds = docs(group)
    out = {}
    for no in sorted(ds):
        if boards and no not in boards:
            continue
        d = ds[no]
        rc, txt = call(proj, ['pcb', 'list', '--include-pads', '--doc', d['pcb']], 1800)
        j = jl(txt) or {}
        cs = (j.get('result') or j or {}).get('components') or []
        conns = []
        for c in cs:
            de = str(c.get('designator') or '').upper()
            if de in ('J1', 'J2', 'J3', 'J4'):
                conns.append({'designator': de, 'layer': c.get('layer'),
                              'pads': [{'padNumber': p.get('padNumber'),
                                        'x': p.get('x'), 'y': p.get('y')}
                                       for p in (c.get('pads') or [])]})
        out[str(no)] = conns
        log('  板%s 连接器 %d 个，焊盘 %d 个'
            % (no, len(conns), sum(len(c['pads']) for c in conns)))
    json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return out
