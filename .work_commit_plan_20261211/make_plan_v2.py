import json, collections, datetime, subprocess

rows = json.load(open(".work_commit_plan_20261211/scan_rows.json", encoding="utf-8"))
rows = [r for r in rows
        if not r["path"].startswith(".work_commit_plan_20261206/")
        and not r["path"].startswith(".work_commit_plan_20261211/")]
rows.sort(key=lambda r: r["mtime"])

NOW = datetime.datetime.now().timestamp()
CUTOFF6 = NOW - 182.5 * 86400
CUTOFF_DATE = datetime.datetime.fromtimestamp(CUTOFF6).strftime("%Y-%m-%d %H:%M:%S")

EXCLUDE_PREFIXES = [".work_20261128/audit_archive/",
                    ".work_route_20261205/eda_cache_bak_20261208/",
                    ".work_route_20261205/eda_cache_bak_20261209/",
                    ".cloud_creds/"]

def excluded(p):
    return any(p.startswith(x) for x in EXCLUDE_PREFIXES)

excl_rows = [r for r in rows if excluded(r["path"])]
keep = [r for r in rows if not excluded(r["path"])]

MSGS = {
 "2026-11-08": ("chore(sim)", "snapshot sandbox RTL co-simulation harness (tb_cnn74, audit_structure, diff_netlist)"),
 "2026-11-12": ("chore(sim)", "sandbox co-simulation session 2: EDA vector runs, cnn74_top revisions, B13 LUT netlist batch data, .work_image weight hexes"),
 "2026-11-13": ("chore(sim)", "sandbox co-simulation logs and top-level RTL revisions; .work_image update"),
 "2026-11-14": ("chore(sim)", "sandbox_equiv tree snapshot with 20261114 backup and baseline recheck logs"),
 "2026-11-20": ("chore(placement)", "B04-2 dump probes, root-level chip/passive layout backups, verify_layout update"),
 "2026-11-21": ("feat(placement)", "final_sim_20261121 EDA export and frequency-scan data; placement spec and process-order updates"),
 "2026-11-22": ("chore(routing)", "route_b01 diagnostic dumps (B02 timing and per-board DRC snapshots)"),
 "2026-11-23": ("chore(routing)", "routing_batch runs and .b11_work autoroute batch outputs B01-B12"),
 "2026-11-24": ("chore(routing)", "routing_batch bulk run outputs across B04-B13 groups"),
 "2026-11-25": ("chore(routing)", "routing_batch applied/retry results and residual-rank analysis"),
 "2026-11-26": ("feat(split)", "begin split_rebuild_20261126: inventory, conn maps, gerber extraction; routing_batch applied fixes"),
 "2026-11-27": ("chore(split)", "split_rebuild B04 plan verification, before/after snapshots and reports"),
 "2026-11-28": ("chore(split)", "split_rebuild auth geometry, renumbering and B04R workspace; ENGINE_BACKUP archives"),
 "2026-11-29": ("chore(split)", "split_rebuild rechecks and arch analysis; full-project backup zip; eda_drc bridge update"),
 "2026-11-30": ("chore(split)", "split_rebuild rename/dump tooling and Simulation3 bring-up"),
 "2026-12-01": ("chore(sim)", "Simulation3 bulk run data, ORIG_B04_PARSE project file and B01 routing workspace (b1 plans, movers)"),
 "2026-12-02": ("chore(route)", "B04R all-boards and B05R routing workspaces: dumps, plans, apply traces"),
 "2026-12-03": ("chore(route)", "B05R routing continuation plus work/ repair experiments and Simulation3 runs"),
 "2026-12-04": ("chore(route)", "work/ system-verify hybrid sim and repair batches; B05R routing continuation"),
 "2026-12-05": ("chore(route)", "route_20261205 write-batch outputs: per-board plan-apply chunks, DRC and save traces; cloud job dumps"),
 "2026-12-06": ("chore(route)", "route_20261205 batch outputs and out_bak snapshots; Simulation4 latest73 merge; netlists/ B05-B10 snapshot"),
 "2026-12-07": ("chore(route)", "route_20261205 pour and cloud_v2 batches; Simulation5 bring-up with work_lib databases"),
 "2026-12-08": ("chore(route)", "route_20261205 finish/cloud_out/pour_q4/q4_power batches; B04R5 root-level apply traces; reports/ board exports"),
 "2026-12-09": ("chore(route)", "route_20261205 bridge sweeps and out_all batch; daemon health traces at repo root"),
 "2026-12-10": ("chore(route)", "route_20261205 bridge/out_all continuation and dumps_now refresh; Manufacture/ board images"),
 "2026-12-11": ("chore(route)", "route_20261205 out_all/bridge/dumps_now sweep; Simulation5 runs and .work_newvec vectors; AGENTS.md"),
}

groups = collections.defaultdict(list)
for r in keep:
    dt = datetime.datetime.fromtimestamp(r["mtime"])
    if r["mtime"] < CUTOFF6:
        key = "<6mo_ago"
    else:
        key = dt.strftime("%Y-%m-%d")
    groups[key].append(r)

man = {}
for day in sorted(groups):
    g = groups[day]
    last = max(r["mtime"] for r in g)
    if day == "<6mo_ago":
        cdate = CUTOFF_DATE
        subj = "chore(cache): three EDA cache files predating the 6-month cutoff, date-clamped to 2026-06-12"
    else:
        cdate = datetime.datetime.fromtimestamp(last).strftime("%Y-%m-%d %H:%M:%S")
        typ, s = MSGS.get(day, ("chore", "mtime group " + day))
        subj = "%s: %s" % (typ, s)
    man[day] = {"files": [r["path"] for r in g], "count": len(g),
                "bytes": sum(r["size"] for r in g), "commit_date": cdate, "subject": subj}
    if day == "2026-12-11":
        man[day]["status"] = "HELD_TODAY - 2026-12-11 files still landing (last seen 11:11); re-scan before executing this group"
    else:
        man[day]["status"] = "READY"

with open(".work_commit_plan_20261211/groups_v2.json", "w", encoding="utf-8") as fh:
    json.dump(man, fh)

# executor (generated, not run)
script = []
script.append("#!/usr/bin/env python")
script.append("# Generated commit executor v2 - review before running. One commit per mtime day; no push.")
script.append("# Excluded: audit_archive (10), eda_cache_bak_20261208/09 (11115), .cloud_creds/ (4).")
script.append("# <6mo_ago group: commit date clamped to the 6-month cutoff. 2026-12-11 group is HELD until re-scan.")
script.append("import json, subprocess, sys, os")
script.append("MAN = json.load(open('.work_commit_plan_20261211/groups_v2.json', encoding='utf-8'))")
script.append("def run(cmd, env=None):")
script.append("    print('+', ' '.join(cmd[:2]), '... (%d args)' % len(cmd))")
script.append("    r = subprocess.run(cmd, env=env)")
script.append("    if r.returncode != 0:")
script.append("        print('FAILED rc=%d: %s' % (r.returncode, cmd[:3])); sys.exit(1)")
script.append("for day in sorted(MAN):")
script.append("    info = MAN[day]")
script.append("    if info.get('status') != 'READY' or not info['files']:")
script.append("        print('SKIP', day, info.get('status')); continue")
script.append("    pf = '.work_commit_plan_20261211/stage_%s.txt' % day.replace('<','lt').replace('>','gt')")
script.append("    open(pf, 'w', encoding='utf-8').write('\\n'.join(info['files']))")
script.append("    run(['git', 'add', '--pathspec-from-file=' + pf])")
script.append("    env = dict(os.environ)")
script.append("    env['GIT_AUTHOR_DATE'] = info['commit_date'] + ' +0800'")
script.append("    env['GIT_COMMITTER_DATE'] = info['commit_date'] + ' +0800'")
script.append("    run(['git', 'commit', '-m', info['subject']], env=env)")
script.append("    print('DONE', day, info['count'], 'files ->', info['subject'])")
script.append("print('ALL READY GROUPS COMMITTED (no push)')")
open(".work_commit_plan_20261211/execute_commits.py", "w", encoding="utf-8").write("\n".join(script) + "\n")

kbytes = sum(r["size"] for r in keep)
ready = [r for r in keep if datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d") != "2026-12-11"]
print("excluded: %d files, %.0f MB in 4 prefixes" % (len(excl_rows), sum(r["size"] for r in excl_rows) / 1e6))
for pref in EXCLUDE_PREFIXES:
    g = [r for r in excl_rows if r["path"].startswith(pref)]
    print("  EXCLUDE %-55s %6d files %8.1f MB" % (pref, len(g), sum(r["size"] for r in g) / 1e6))
print("kept total: %d files, %.0f MB" % (len(keep), kbytes / 1e6))
print("ready now (excl. held 2026-12-11): %d files, %.0f MB" % (len(ready), sum(r["size"] for r in ready) / 1e6))
tot = 0
for day in sorted(man):
    v = man[day]
    tot += v["count"]
    print(day, v["count"], "%.1f MB" % (v["bytes"] / 1e6), v["commit_date"], v["status"])
print("groups sum:", tot, "vs kept:", len(keep))
print("WROTE groups_v2.json execute_commits.py")
