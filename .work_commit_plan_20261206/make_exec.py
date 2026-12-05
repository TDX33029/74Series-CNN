import json, datetime, os

rows = json.load(open(".work_commit_plan_20261206/scan_rows.json", encoding="utf-8"))
rows = [r for r in rows if not r["path"].startswith(".work_commit_plan_20261206/")]

EXCLUDE_PREFIX = ".work_20261128/audit_archive/"
excluded = sorted(r["path"] for r in rows if r["path"].startswith(EXCLUDE_PREFIX))
keep = [r for r in rows if not r["path"].startswith(EXCLUDE_PREFIX)]
held = [r for r in keep if datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d") == "2026-12-06"]
ready = [r for r in keep if r not in held]

manifest = json.load(open(".work_commit_plan_20261206/groups.json", encoding="utf-8"))
for day in list(manifest):
    files = [f for f in manifest[day]["files"] if not f.startswith(EXCLUDE_PREFIX)]
    if day == "2026-12-06":
        files = []
    man_files = set(files)
    size = sum(r["size"] for r in keep if r["path"] in man_files)
    manifest[day]["files"] = files
    manifest[day]["count"] = len(files)
    manifest[day]["bytes"] = size
    if day == "2026-12-06":
        manifest[day]["status"] = "HELD - writer still running; re-scan after writer exits"
    else:
        manifest[day]["status"] = "READY"

# recompute commit dates from kept files only
bymap = {r["path"]: r["mtime"] for r in keep}
for day, info in manifest.items():
    if info["files"]:
        info["commit_date"] = datetime.datetime.fromtimestamp(
            max(bymap[f] for f in info["files"] if f in bymap)).strftime("%Y-%m-%d %H:%M:%S")

with open(".work_commit_plan_20261206/groups_v2.json", "w", encoding="utf-8") as fh:
    json.dump(manifest, fh)

# execution script (generated, NOT run yet)
script = []
script.append("#!/usr/bin/env python")
script.append("# Generated commit executor - review before running. One commit per mtime day.")
script.append("# Excludes: .work_20261128/audit_archive/* (10 files, user decision 2026-12-06).")
script.append("# 2026-12-06 group is HELD until the EDA writer exits, then re-scan.")
script.append("import json, subprocess, datetime, sys")
script.append("MAN = json.load(open('.work_commit_plan_20261206/groups_v2.json', encoding='utf-8'))")
script.append("def run(cmd, env=None):")
script.append("    print('+', ' '.join(cmd[:2]), '... (%d args)' % len(cmd))")
script.append("    r = subprocess.run(cmd, env=env)")
script.append("    if r.returncode != 0:")
script.append("        print('FAILED rc=%d: %s' % (r.returncode, cmd[:3])); sys.exit(1)")
script.append("for day in sorted(MAN):")
script.append("    info = MAN[day]")
script.append("    if info.get('status') != 'READY' or not info['files']:")
script.append("        print('SKIP', day, info.get('status')); continue")
script.append("    # write pathspec file to avoid argv limits")
script.append("    pf = '.work_commit_plan_20261206/stage_%s.txt' % day")
script.append("    open(pf, 'w', encoding='utf-8').write('\\n'.join(info['files']))")
script.append("    run(['git', 'add', '--pathspec-from-file=' + pf])")
script.append("    env = dict(__import__('os').environ)")
script.append("    env['GIT_AUTHOR_DATE'] = info['commit_date'] + ' +0800'")
script.append("    env['GIT_COMMITTER_DATE'] = info['commit_date'] + ' +0800'")
script.append("    run(['git', 'commit', '-m', info['subject']], env=env)")
script.append("    print('DONE', day, info['count'], 'files ->', info['subject'])")
script.append("print('ALL READY GROUPS COMMITTED (no push)')")
open(".work_commit_plan_20261206/execute_commits.py", "w", encoding="utf-8").write("\n".join(script) + "\n")

kbytes = sum(r["size"] for r in keep)
rbytes = sum(r["size"] for r in ready)
print("excluded audit_archive files: %d (%.0f MB)" % (len(excluded), sum(os.stat(p).st_size for p in excluded) / 1e6))
for p in excluded:
    print("  EXCLUDE", round(os.stat(p).st_size / 1e6, 1), "MB", p)
print("kept total: %d files, %.0f MB" % (len(keep), kbytes / 1e6))
print("ready now (excl. 2026-12-06 held): %d files, %.0f MB" % (len(ready), rbytes / 1e6))
print("held 2026-12-06 tail at scan time: %d files" % len(held))
total_ready = sum(v["count"] for v in manifest.values())
print("READY groups files sum:", total_ready)
for day in sorted(manifest):
    v = manifest[day]
    print(day, v["count"], "%.1f MB" % (v["bytes"] / 1e6), v["commit_date"], v["status"])
