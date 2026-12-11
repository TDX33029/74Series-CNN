#!/usr/bin/env python
# Generated commit executor v2 - review before running. One commit per mtime day; no push.
# Excluded: audit_archive (10), eda_cache_bak_20261208/09 (11115), .cloud_creds/ (4).
# <6mo_ago group: commit date clamped to the 6-month cutoff. 2026-12-11 group is HELD until re-scan.
import json, subprocess, sys, os
MAN = json.load(open('.work_commit_plan_20261211/groups_v2.json', encoding='utf-8'))
def run(cmd, env=None):
    print('+', ' '.join(cmd[:2]), '... (%d args)' % len(cmd))
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        print('FAILED rc=%d: %s' % (r.returncode, cmd[:3])); sys.exit(1)
for day in sorted(MAN):
    info = MAN[day]
    if info.get('status') != 'READY' or not info['files']:
        print('SKIP', day, info.get('status')); continue
    pf = '.work_commit_plan_20261211/stage_%s.txt' % day.replace('<','lt').replace('>','gt')
    open(pf, 'w', encoding='utf-8').write('\n'.join(info['files']))
    run(['git', 'add', '--pathspec-from-file=' + pf])
    env = dict(os.environ)
    env['GIT_AUTHOR_DATE'] = info['commit_date'] + ' +0800'
    env['GIT_COMMITTER_DATE'] = info['commit_date'] + ' +0800'
    run(['git', 'commit', '-m', info['subject']], env=env)
    print('DONE', day, info['count'], 'files ->', info['subject'])
print('ALL READY GROUPS COMMITTED (no push)')
