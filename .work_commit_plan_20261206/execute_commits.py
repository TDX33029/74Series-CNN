#!/usr/bin/env python
# Generated commit executor - review before running. One commit per mtime day.
# Excludes: .work_20261128/audit_archive/* (10 files, user decision 2026-12-06).
# 2026-12-06 group is HELD until the EDA writer exits, then re-scan.
import json, subprocess, datetime, sys
MAN = json.load(open('.work_commit_plan_20261206/groups_v2.json', encoding='utf-8'))
def run(cmd, env=None):
    print('+', ' '.join(cmd[:2]), '... (%d args)' % len(cmd))
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        print('FAILED rc=%d: %s' % (r.returncode, cmd[:3])); sys.exit(1)
for day in sorted(MAN):
    info = MAN[day]
    if info.get('status') != 'READY' or not info['files']:
        print('SKIP', day, info.get('status')); continue
    # write pathspec file to avoid argv limits
    pf = '.work_commit_plan_20261206/stage_%s.txt' % day
    open(pf, 'w', encoding='utf-8').write('\n'.join(info['files']))
    run(['git', 'add', '--pathspec-from-file=' + pf])
    env = dict(__import__('os').environ)
    env['GIT_AUTHOR_DATE'] = info['commit_date'] + ' +0800'
    env['GIT_COMMITTER_DATE'] = info['commit_date'] + ' +0800'
    run(['git', 'commit', '-m', info['subject']], env=env)
    print('DONE', day, info['count'], 'files ->', info['subject'])
print('ALL READY GROUPS COMMITTED (no push)')
