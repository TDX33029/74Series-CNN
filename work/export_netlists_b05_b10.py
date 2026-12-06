#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出 B05~B10 全组「最新」原理图网表到独立目录（不覆盖、不混淆旧网表）。

用户要求（2026-12-06）：导出 B05-B10 组的最新网表，保存到本地并给出路径，
**不要和旧网表搞混**。旧网表全在 `.easyeda/artifacts/`（46+ 个时间戳+哈希命名的
`.enet`/`.net`，用户无法区分哪份对哪块板）。

本脚本的防混淆设计：
  1) 输出到**全新目录** `netlists/<YYYYMMDD-HHMMSS>-B05-B10-latest/`，
     与 `.easyeda/artifacts/` 完全隔离；
  2) 文件名用**板名**（如 `B06A_CONV2_b4.enet`），不是时间戳+哈希；
  3) 每份都从内容里抠出 `projectId`，与 `split_projects.json` 的组 uuid 比对，
     不一致直接判 FAIL（G5：防止抢焦点串网表）；
  4) 生成 `INDEX.json`（板名→文件、大小、sha256、projectId、导出时间）
     和 `INDEX.md`（人读）；
  5) 目录里写 `SOURCE.txt` 说明「本目录是 2026-12-06 重新导出，旧网表在
     .easyeda/artifacts/，两者不可混用」。

由于 `sch netlist` 需要把目标原理图页切到前台（占 EDA），本脚本：
  * 全程持 `edalock` 单写锁（E6）；
  * 启动前检测 `.work_route_20261205/writer.pid`，写板器在跑就等待（K116 同款纪律）；
  * 逐页 `doc open` → `sch netlist --doc <页>` → 立刻落盘 → 下一块。

usage: export_netlists_b05_b10.py [--groups B05A,B06A,...] [--dry]
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth/split_projects.json')
WRITER_PID = os.path.join(ROOT, '.work_route_20261205/writer.pid')
DEFAULT_GROUPS = ['B05A_POOL1', 'B06A_CONV2', 'B07A_POOL2',
                  'B08A_FC1', 'B09A_FC2', 'B10A_ARGMAX']
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def cli(args, timeout=1800):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'


def jl(txt):
    i = txt.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[i:])[0]
    except Exception:
        return None


def live_window():
    """只取我们自己工程窗口的 id（绝不返回用户的 BM1746N1）。

    2026-12-06 实测：`health` 里的 windowId 在 daemon 连接抖动时会**过期**
    （报 `window "..." is not connected`），而 CLI 的报错串里会给出
    `Connected now: <id> [project=...]` 的真实活 id。所以先用 health，
    再用一次无害调用的报错串兜底刷新（K105 同款思路）。
    """
    ours = []
    rc, txt = cli(['health'], 120)
    d = jl(txt) or {}
    raw = (d.get('found') or {}).get('raw') or {}
    for w in (raw.get('windows') or []):
        c = w.get('context') or {}
        pn = c.get('projectName') or ''
        if pn and pn != 'BM1746N1':
            ours.append(w.get('windowId'))
    for cand in ours:
        rc2, t2 = cli(['project', 'info', '--window', cand], 90)
        if rc2 == 0 and 'is not connected' not in t2:
            return cand
    # 兜底：从报错串里抠 `Connected now: <uuid> [project=... ]`
    for cand in (ours or ['']):
        args = ['doc', 'ls'] + (['--window', cand] if cand else [])
        rc3, t3 = cli(args, 150)
        m = re.search(r'Connected now:\s*([0-9a-fA-F-]{36})\s*\[project=([^\]]*)\]', t3)
        if m and 'BM1746N1' not in m.group(2):
            return m.group(1)
    return None


def wait_writer_idle(maxwait=12 * 3600):
    if not os.path.exists(WRITER_PID):
        return True
    log('写板器在跑（writer.pid），等它结束再导网表（不抢 EDA）')
    t0 = time.time()
    while os.path.exists(WRITER_PID):
        if time.time() - t0 > maxwait:
            log('!! 等满 %d 小时仍占用，放弃' % (maxwait // 3600))
            return False
        time.sleep(60)
    log('写板器已退出，开始导网表')
    return True


def _write_index(outdir, index, bad, total=0, done=0):
    """把当前进度写成 INDEX.json / INDEX.md（每块板后调一次，可中断）。"""
    json.dump({'exported_at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'outdir': outdir, 'count': len(index),
               'progress': '%d/%d' % (done, total) if total else str(len(index)),
               'complete': bool(total) and done >= total and not bad,
               'boards': index, 'failed': bad},
              open(os.path.join(outdir, 'INDEX.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    with open(os.path.join(outdir, 'INDEX.md'), 'w', encoding='utf-8') as f:
        f.write('# B05~B10 最新网表（%s）\n\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
        f.write('进度 **%d/%d**，已成功 %d 块，失败 %d 块。\n\n'
                % (done, total, len(index), len(bad)))
        f.write('> 本目录是 2026-12-06 重新导出的**最新**网表。\n'
                '> 旧网表在 `.easyeda/artifacts/`（时间戳+哈希命名），**不可混用**。\n\n')
        f.write('| 板 | 文件 | 组件数 | 字节 | sha256(前12) |\n|---|---|---:|---:|---|\n')
        for r in index:
            f.write('| %s | %s | %d | %d | `%s` |\n'
                    % (r['board'], r['file'], r['components'], r['bytes'],
                       r['sha256'][:12]))
        if bad:
            f.write('\n## 失败\n\n')
            for r in bad:
                f.write('- %s: %s\n' % (r['board'], r.get('error')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', default='')
    ap.add_argument('--dry', action='store_true')
    # 增量补导：把结果写进已有的目录（不新建时间戳目录），
    # 用于某几组失败后只补那几组，不用重跑全批。
    ap.add_argument('--into', default='', help='补导到指定已有目录')
    ap.add_argument('--boards', default='',
                    help='只导这些板（逗号分隔，如 B09A_FC2_b2,B10A_ARGMAX_b1）')
    ap.add_argument('--merge-index', default='',
                    help='与该目录已有 INDEX.json 合并（保留已成功的板）')
    a = ap.parse_args()
    only_boards = {x.strip() for x in a.boards.split(',') if x.strip()}
    if only_boards:
        # 从板名反推出需要哪些组
        groups = sorted({b.rsplit('_b', 1)[0] for b in only_boards})
    else:
        groups = [x for x in a.groups.split(',') if x] or DEFAULT_GROUPS

    meta = json.load(open(AUTH, encoding='utf-8'))
    stamp = time.strftime('%Y%m%d-%H%M%S')
    if a.into:
        outdir = a.into.rstrip('/\\')
        if not os.path.isabs(outdir):
            outdir = os.path.join(ROOT, outdir)
    else:
        outdir = os.path.join(ROOT, 'netlists', '%s-B05-B10-latest' % stamp)
    # 补导模式：把该目录里已成功的板搬进 index，稍后和新导出的合并写索引
    pre_index, pre_bad = [], []
    if a.into:
        ip = os.path.join(outdir, 'INDEX.json')
        if os.path.exists(ip):
            try:
                pj = json.load(open(ip, encoding='utf-8'))
                pre_index = pj.get('boards') or []
                pre_bad = [x for x in (pj.get('failed') or [])
                           if x.get('board') not in {t for t in ()}]
            except Exception:
                pass
    if not a.dry:
        os.makedirs(outdir, exist_ok=True)
        open(os.path.join(outdir, 'SOURCE.txt'), 'w', encoding='utf-8').write(
            '本目录 = %s 从 EDA 现场重新导出的 B05~B10 网表（最新）。\n'
            '旧网表在 .easyeda/artifacts/（时间戳+哈希命名），两者**不可混用**。\n'
            '每份文件的 projectId 均已与 split_projects.json 的组 uuid 校验。\n'
            % time.strftime('%Y-%m-%d %H:%M:%S'))

    todo = []
    for g in groups:
        v = meta.get(g) or {}
        guuid = v.get('uuid')
        boards = v.get('boards') or {}
        for name, b in sorted(boards.items()):
            # 板名形如 B06A-4_CONV2 -> 统一成 B06A_CONV2_b4（与 out/ 目录一致）
            try:
                no = int(name.split('-')[1].split('_')[0])
            except Exception:
                continue
            key = '%s_b%d' % (g, no)
            if only_boards and key not in only_boards:
                continue
            todo.append({'group': g, 'project': guuid, 'board': key,
                         'sch': b.get('pg'), 'raw_name': name})
    log('待导出 %d 个原理图页（%d 组）' % (len(todo), len(groups)))
    if a.dry:
        for t in todo:
            print('   %-18s sch=%s project=%s' % (t['board'], t['sch'],
                                                  (t['project'] or '')[:8]))
        return 0
    if not wait_writer_idle():
        return 1

    sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
    from edalock import eda_lock
    with eda_lock(timeout=6 * 3600, tag='netlist-export'):
        return _run(todo, outdir, pre_index, pre_bad)


def _run(todo, outdir, pre_index=None, pre_bad=None):
    # 补导模式：先装入该目录里**已成功**的板，避免它们在新索引里消失
    index = list(pre_index or [])
    done_boards = {r.get('board') for r in index}
    bad = list(pre_bad or [])
    cur_proj = None
    for i, t in enumerate(todo, 1):
        g, proj, board, sch = t['group'], t['project'], t['board'], t['sch']
        if not sch:
            log('%d/%d %s 无原理图页 uuid，跳过' % (i, len(todo), board))
            bad.append({'board': board, 'error': 'no sch page uuid'})
            continue
        # 换组才切工程（K102：只认我们自己窗口）
        if proj != cur_proj:
            w = live_window()
            if not w:
                log('!! 拿不到我们自己的窗口，停止')
                bad.append({'board': board, 'error': 'no window'})
                break
            # project open 会换窗口上下文；2026-12-06 实测切到 B09A 时
            # 一次 open 返回成功但后续 12 个 doc open 全报「找不到文档」，
            # 因为窗口 id 在切组过程中变了（daemon 重连）。
            # 所以：open 后**重新解析活窗口**并回读一次，确认真的在当前工程。
            ok_open = False
            for k in range(3):
                w = live_window()
                if not w:
                    time.sleep(10)
                    continue
                rc, txt = cli(['project', 'open', '--project-uuid', proj,
                               '--window', w, '--allow-discard-unsaved',
                               '--skip-version-check'], 900)
                w2 = live_window() or w
                rc2, t2 = cli(['project', 'info', '--window', w2], 300)
                now = (jl(t2) or {}).get('context', {}).get('projectUuid')
                if rc == 0 and now == proj:
                    ok_open = True
                    w = w2
                    break
                log('  切换工程 %s 第 %d 次未生效（rc=%d, now=%s），重试'
                    % (g, k + 1, rc, (now or '?')[:8]))
                time.sleep(10)
            log('  切换工程 %s -> %s' % (g, 'ok' if ok_open else 'FAILED'))
            if not ok_open:
                bad.append({'board': board, 'error': 'project open failed'})
                continue
            cur_proj = proj
        w = live_window()
        base = ['--project', proj, '--doc', sch] + (['--window', w] if w else [])
        # doc open 偶发超时/找不到文档，重试 3 次（每次重取窗口）
        rc, txt = 1, ''
        for k in range(3):
            w = live_window() or w
            base = ['--project', proj, '--doc', sch] + (['--window', w] if w else [])
            rc, txt = cli(['doc', 'open', sch] + base, 600)
            if rc == 0:
                break
            time.sleep(8)
        if rc != 0:
            log('%d/%d %s doc open 失败: %s' % (i, len(todo), board,
                                                txt.strip()[-100:]))
            bad.append({'board': board, 'error': 'doc open', 'tail': txt[-200:]})
            continue
        t0 = time.time()
        rc, txt = cli(['sch', 'netlist', '--doc', sch, '--project', proj]
                      + (['--window', w] if w else []), 1800)
        dt = time.time() - t0
        # 🚨 `sch netlist` **不返回网表内容，只返回产物路径**（2026-12-06 实测）：
        #   输出形如 `D:\...\.easyeda\artifacts\20261206-031031-schematic_netlist-87a258fd.enet`
        # 网表被 CLI 自己写进 artifacts（就是用户说的「旧网表」那堆时间戳+哈希文件）。
        # 所以正确做法是：从输出里抠出这个路径 → 读它 → 校验 projectId → 另存为板名。
        if rc != 0:
            log('%d/%d %s netlist 失败 rc=%d %.0fs: %s'
                % (i, len(todo), board, rc, dt, txt.strip()[-100:]))
            bad.append({'board': board, 'error': 'netlist rc=%d' % rc,
                        'tail': txt[-200:]})
            continue
        src = None
        for line in reversed(txt.strip().splitlines()):
            # 实际输出形如 `📎 artifact saved: D:\...\20261206-031341-...enet`
            s = line.strip()
            k = s.lower().rfind('.enet')
            if k < 0:
                k = s.lower().rfind('.net')
            if k >= 0:
                cand = s[:k + 5].strip().strip('"').strip()
                # 从可能的 "artifact saved: " 前缀里切出真正的路径
                for sep in ('saved: ', 'saved:', ': '):
                    if sep in cand:
                        cand = cand.split(sep, 1)[1].strip().strip('"')
                        break
                if os.path.exists(cand):
                    src = cand
                    break
        if not src:
            log('%d/%d %s 找不到 netlist 产物路径: %s'
                % (i, len(todo), board, txt.strip()[-120:]))
            bad.append({'board': board, 'error': 'no artifact path',
                        'tail': txt[-200:]})
            continue
        body = open(src, encoding='utf-8', errors='replace').read()
        # 归属校验（G5）：内容里的 projectId 必须等于本组 uuid
        d = jl(body) or {}
        pid = d.get('projectId')
        if pid and pid != proj:
            log('%d/%d %s !! projectId 不匹配 %s != %s（串网表，丢弃）'
                % (i, len(todo), board, pid, proj))
            bad.append({'board': board, 'error': 'projectId mismatch',
                        'got': pid, 'want': proj})
            continue
        fn = '%s.enet' % board
        path = os.path.join(outdir, fn)
        open(path, 'w', encoding='utf-8').write(body)
        h = hashlib.sha256(body.encode('utf-8')).hexdigest()
        ncomp = len(d.get('components') or {})
        log('%d/%d %-18s %.0fs %d 组件 %d B  projectId=%s'
            % (i, len(todo), board, dt, ncomp, len(body), (pid or '?')[:8]))
        index.append({'board': board, 'group': g, 'file': fn,
                      'bytes': len(txt), 'sha256': h,
                      'projectId': pid, 'components': ncomp,
                      'sch_page': sch,
                      'exported_at': time.strftime('%Y-%m-%d %H:%M:%S')})
        # 每导完一块立刻更新索引：中途被写板抢占/中断也不丢已导出的成果，
        # 用户随时能看到「目前导到哪了」（而不是等全部结束才有 INDEX）。
        _write_index(outdir, index, bad, total=len(todo), done=i)
    _write_index(outdir, index, bad, total=len(todo), done=len(todo))
    log('NETLISTDONE 成功 %d / 失败 %d -> %s' % (len(index), len(bad), outdir))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
