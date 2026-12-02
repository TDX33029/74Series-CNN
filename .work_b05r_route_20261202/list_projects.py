#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Enumerate EasyEDA projects to find the B05R..B10R series."""
import json, os, subprocess, sys

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
CODE = ("var ids = eda.dmt_Project.getAllProjectsUuid();"
        "var out = [];"
        "for (var i = 0; i < ids.length; i++) {"
        "  try { var p = eda.dmt_Project.getProjectInfo(ids[i]);"
        "    out.push({uuid: ids[i], name: p && (p.name || p.projectName || ''), raw: p}); }"
        "  catch (e) { out.push({uuid: ids[i], name: '', err: '' + e}); }"
        "}"
        "return out;")


def main():
    win = sys.argv[1] if len(sys.argv) > 1 else None
    args = ['easyeda', 'debug', 'exec', '--code', CODE]
    if win:
        args += ['--window', win]
    r = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=ENV, timeout=300)
    print(r.stdout[-200:] if r.returncode else '')
    s = r.stdout
    i = s.find('{')
    if i < 0:
        print('FAILED', r.returncode, s[:300], r.stderr[:300])
        return 1
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    res = d.get('result') or d.get('value') or d
    json.dump(d, open('.work_b05r_route_20261202/projects_raw.json', 'w',
                      encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved projects_raw.json')


if __name__ == '__main__':
    sys.exit(main())
