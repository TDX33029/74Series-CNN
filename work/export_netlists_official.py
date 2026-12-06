#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用**官方桥**（localhost:49620）导出 Protel2 网表（D2 规定的原理图通道）。

用户 2026-12-06 追加任务：把 B01-B04、B11-B13 的网表导出到 B05-B10 那个文件夹，
用于检查「修改连接器后」的系统联合仿真。

为什么必须走官方桥而不是第三方 CLI：
  * `easyeda sch netlist` 只能出 `.enet`，而 `.enet` 的 `nets` 是**空数组**，
    只有器件没有连接 —— 不能喂给 Multisim/任何网表级仿真（2026-12-06 实测）。
  * 官方桥的 `eda.sch_ManufactureData.getNetlistFile("nl","Protel2")`
    出的是 Protel2 格式：`[ 器件段 ]` + `( 网名 脚 封装 类型 )` **带完整网段**。
  * D2：原理图相关工作 → 官方插件 + 官方 skill（easyeda-api，桥 localhost:49620）。

板→原理图页的映射**不靠猜**：`eda.dmt_Board.getAllBoardsInfo()` 每块板自带
`schematic.uuid` 与 `schematic.page[]`，整张 schematic 的多页会被
`getNetlistFile` 自动合并（这正是我们要的：主板页 + B0x_Conn 连接器页）。

usage: export_netlists_official.py --into <目录> [--boards B01_SUPERVISOR,...] [--dry]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BRIDGE = 'http://localhost:49620'


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def ex(code, timeout=600):
    """调官方桥。EDA 端 await 的长操作要留足 timeout。"""
    req = urllib.request.Request(
        BRIDGE + '/execute',
        data=json.dumps({'code': code}).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    if not d.get('success'):
        raise RuntimeError('bridge: %s' % (d.get('error') or d)[:300])
    return d.get('result')


def bridge_health():
    try:
        with urllib.request.urlopen(BRIDGE + '/health', timeout=20) as r:
            return json.load(r)
    except Exception as e:
        return {'edaConnected': False, 'err': str(e)}


# 板名 -> 输出文件名（保持与 B05-B10 目录一致的 `Bxx_模块_bN` 风格）
def out_name(board):
    b = board
    # B05A-1_POOL1 -> B05A_POOL1_b1（B05~B10 组，与 out/ 目录命名一致）
    m = re.fullmatch(r'(B\d\d[A-Z])-(\d+)_(.+)', b)
    if m:
        return '%s_%s_b%s' % (m.group(1), m.group(3), m.group(2))
    # B03-1_MEMORY -> B03A_MEMORY_b1（旧整机 B03 8 板）
    m = re.fullmatch(r'(B\d\d)-(\d+)_(.+)', b)
    if m:
        return '%sA_%s_b%s' % (m.group(1), m.group(3), m.group(2))
    # B01_SUPERVISOR -> B01A_SUPERVISOR_b1
    m = re.fullmatch(r'(B\d\d)_(.+)', b)
    if m:
        return '%sA_%s_b1' % (m.group(1), m.group(2))
    return re.sub(r'[^A-Za-z0-9_.-]', '_', b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--into', required=True)
    ap.add_argument('--boards', default='')
    ap.add_argument('--project', default='f915e75a7ef6476a9362d994bfcd2727')
    ap.add_argument('--dry', action='store_true')
    # 多工程模式：B05~B10 各自是独立工程，必须逐个 openProject 再导
    ap.add_argument('--groups', default='',
                    help='逗号分隔的「组名=uuid=板名前缀」，如 B05R_POOL1=2a6c..=B05')
    ap.add_argument('--force', action='store_true', help='已存在也重导')
    a = ap.parse_args()

    outdir = a.into if os.path.isabs(a.into) else os.path.join(ROOT, a.into)

    # ── 多工程模式：B05~B10 是独立工程，逐个 openProject → 导出 ──
    if a.groups:
        h = bridge_health()
        if not h.get('edaConnected'):
            log('!! 官方桥没连上 EDA: %s' % h)
            return 2
        os.makedirs(outdir, exist_ok=True)
        total_ok = total_bad = 0
        for spec in [x for x in a.groups.split(',') if x.strip()]:
            gname, guuid, prefix = (spec.split('=') + ['', ''])[:3]
            log('=== 工程 %s (%s) 前缀 %s' % (gname, guuid[:8], prefix))
            ok, bad = export_project(
                outdir, guuid,
                only=lambda n, p=prefix: n.startswith(p),
                force=a.force, dry=a.dry, write_md=False)
            total_ok += ok
            total_bad += bad
            log('   %s: 成功 %d 失败 %d' % (gname, ok, bad))
        _write_master_index(outdir)
        log('GROUPSDONE 成功 %d / 失败 %d' % (total_ok, total_bad))
        return 0 if total_bad == 0 else 1

    want = {x.strip() for x in a.boards.split(',') if x.strip()}
    ok, bad = export_project(outdir, a.project,
                            only=(lambda n: n in want) if want else None,
                            force=a.force, dry=a.dry,
                            write_md=not want)
    return 0 if bad == 0 else 1


def _write_master_index(outdir):
    """把 INDEX.json 渲染成人读的 INDEX.md（全系统 73 块）。"""
    p = os.path.join(outdir, 'INDEX.json')
    if not os.path.exists(p):
        return
    d = json.load(open(p, encoding='utf-8'))
    rows = sorted(d.get('boards') or [], key=lambda r: r['board'])
    with open(os.path.join(outdir, 'INDEX.md'), 'w', encoding='utf-8') as f:
        f.write('# 74CNN 全系统网表（Protel2，%s）\n\n'
                % time.strftime('%Y-%m-%d %H:%M:%S'))
        f.write('**共 %d 块板**，格式 **Protel2**：`[ 器件段 ]` + `( 网名 脚 封装 类型 )`，\n'
                '带完整网段，可直接喂 Multisim / 任何网表级仿真。\n\n' % len(rows))
        f.write('> 全部经官方桥 `eda.sch_ManufactureData.getNetlistFile("nl","Protel2")` '
                '**现场导出**，逐板校验「网段数 > 0」。\n'
                '> 旧的 `.easyeda/artifacts/*.enet` 是 `.enet` 格式，`nets` 为空数组，**不可用于仿真**。\n\n')
        f.write('| 板 | EDA 板名 | 器件 | 网 | 字节 | sha256(12) |\n|---|---|---:|---:|---:|---|\n')
        for r in rows:
            f.write('| %s | %s | %d | %d | %d | `%s` |\n'
                    % (r['board'], r.get('eda_board', ''), r['components'],
                       r.get('nets', 0), r['bytes'], r['sha256'][:12]))
        if d.get('failed'):
            f.write('\n## 失败\n\n')
            for r in d['failed']:
                f.write('- %s: %s\n' % (r.get('board'), r.get('error')))


def export_project(outdir, project_uuid, only=None, force=False,
                   dry=False, write_md=False):
    """导出某个工程下满足 only(name) 的板。返回 (成功数, 失败数)。"""
    cur = json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo();'
                        'return JSON.stringify({u:p.uuid,n:p.name});'))
    if cur.get('u') != project_uuid:
        log('前台是 %s，切到 %s' % (cur.get('n'), project_uuid[:8]))
        okp = ex('return String(await eda.dmt_Project.openProject("%s"))' % project_uuid)
        if str(okp).lower() != 'true':
            log('!! openProject 返回 %s' % okp)
            return 0, 1
        time.sleep(3)
        cur = json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo();'
                            'return JSON.stringify({u:p.uuid,n:p.name});'))
        if cur.get('u') != project_uuid:
            log('!! 切工程失败，仍是 %s' % cur)
            return 0, 1
    log('工程确认 %s (%s)' % (cur.get('n'), (cur.get('u') or '')[:8]))

    boards = json.loads(ex('var b=await eda.dmt_Board.getAllBoardsInfo();'
                           'return JSON.stringify(b.map(function(x){return {'
                           'name:x.name, sch:x.schematic&&x.schematic.uuid,'
                           'pcb:x.pcb&&x.pcb.uuid,'
                           'pages:(x.schematic&&x.schematic.page||[]).map(function(p){'
                           'return {n:p.name,u:p.uuid};})} }));'))
    log('工程内 %d 块板' % len(boards))

    todo = []
    for b in sorted(boards, key=lambda x: x['name']):
        if only and not only(b['name']):
            continue
        if not b.get('sch') or not b.get('pages'):
            log('  %-22s 无原理图/页，跳过' % b['name'])
            continue
        todo.append(b)
    log('待导出 %d 块: %s' % (len(todo), [t['name'] for t in todo]))
    if dry:
        for t in todo:
            log('   %-22s pages=%s out=%s.enet'
                % (t['name'], [p['n'] for p in t['pages']], out_name(t['name'])))
        return 0, 0

    os.makedirs(outdir, exist_ok=True)
    ip = os.path.join(outdir, 'INDEX.json')
    index, bad = [], []
    if os.path.exists(ip):
        try:
            pj = json.load(open(ip, encoding='utf-8'))
            index = [r for r in (pj.get('boards') or []) if r.get('board')]
            bad = [r for r in (pj.get('failed') or [])]
        except Exception:
            pass

    nok = nbad = 0
    have = {r['board']: r for r in index}
    for i, b in enumerate(todo, 1):
        name = b['name']
        key = out_name(name)
        fp = os.path.join(outdir, key + '.enet')
        if os.path.exists(fp) and not force:
            # 已有文件必须自证「带网段」，空网的旧文件要重导
            try:
                old = open(fp, encoding='utf-8', errors='replace').read()
            except Exception:
                old = ''
            if old.count('\n(') > 0:
                log('%d/%d %-22s 已存在且带网段，跳过' % (i, len(todo), name))
                continue
            log('%d/%d %-22s 已有文件网段为 0，重导' % (i, len(todo), name))
        page = b['pages'][0]['u']
        code = '''
        const tabId = await eda.dmt_EditorControl.openDocument("%s");
        await new Promise(function(r){setTimeout(r,1200);});
        const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
        if (!doc || doc.documentType !== 1) {
          return JSON.stringify({err:"not schematic page: "+(doc&&doc.documentType)});
        }
        let file=null, err=null;
        try { file = await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); }
        catch(e){ err = String(e); }
        if (!file) return JSON.stringify({err: err||"netlist file undefined"});
        const text = await file.text();
        try { await eda.dmt_EditorControl.closeDocument(tabId); } catch(e){}
        return JSON.stringify({text:text});
        ''' % page
        try:
            r = json.loads(ex(code, timeout=900))
        except Exception as e:
            log('%d/%d %-22s 失败: %s' % (i, len(todo), name, e))
            bad.append({'board': key, 'eda_board': name, 'error': str(e)[:200]})
            nbad += 1
            continue
        if not isinstance(r, dict) or 'text' not in r:
            log('%d/%d %-22s 导出失败: %s' % (i, len(todo), name, str(r)[:200]))
            bad.append({'board': key, 'eda_board': name, 'error': str(r)[:200]})
            nbad += 1
            continue
        text = r['text']
        ncomp = text.count('\n[') + (1 if text.startswith('[') else 0)
        nnets = text.count('\n(')
        if nnets == 0:
            log('%d/%d %-22s !! 网段为 0，拒收' % (i, len(todo), name))
            bad.append({'board': key, 'eda_board': name, 'error': 'zero net sections'})
            nbad += 1
            continue
        with open(fp, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        hh = hashlib.sha256(text.encode('utf-8')).hexdigest()
        log('%d/%d %-22s comps=%d nets=%d %d B -> %s'
            % (i, len(todo), name, ncomp, nnets, len(text), key + '.enet'))
        rec = {'board': key, 'eda_board': name, 'file': key + '.enet',
               'components': ncomp, 'nets': nnets, 'bytes': len(text),
               'sha256': hh, 'format': 'Protel2',
               'sch_schematic': b['sch'], 'sch_page': page,
               'project': project_uuid,
               'exported_at': time.strftime('%Y-%m-%d %H:%M:%S')}
        index = [r for r in index if r.get('board') != key] + [rec]
        bad = [r for r in bad if r.get('board') != key]
        have[key] = rec
        nok += 1
        json.dump({'exported_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'outdir': outdir, 'count': len(index),
                   'complete': not bad,
                   'boards': sorted(index, key=lambda r: r['board']),
                   'failed': bad},
                  open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    json.dump({'exported_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'outdir': outdir,
               'count': len(index), 'complete': not bad,
               'boards': sorted(index, key=lambda r: r['board']),
               'failed': bad},
              open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if write_md:
        _write_master_index(outdir)
    log('  本工程 成功 %d / 失败 %d（累计 %d 块）' % (nok, nbad, len(index)))
    return nok, nbad


if __name__ == '__main__':
    raise SystemExit(main())
