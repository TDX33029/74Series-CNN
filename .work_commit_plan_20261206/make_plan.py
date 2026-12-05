import json, collections, datetime, os
rows = json.load(open(".work_commit_plan_20261206/scan_rows.json", encoding="utf-8"))
rows = [r for r in rows if not r["path"].startswith(".work_commit_plan_20261206/")]
rows.sort(key=lambda r: r["mtime"])
NOW = datetime.datetime.now().timestamp()
CUTOFF6 = NOW - 182.5*86400
MSGS = {
 "2026-11-08": ("chore(sim)", "snapshot sandbox RTL co-simulation harness (tb_cnn74, audit_structure, diff_netlist)"),
 "2026-11-12": ("chore(sim)", "sandbox co-simulation session 2: EDA vector runs, cnn74_top revisions, B13 LUT netlist batch data"),
 "2026-11-13": ("chore(sim)", "sandbox co-simulation logs and top-level RTL revisions"),
 "2026-11-14": ("chore(sim)", "sandbox_equiv tree snapshot with 20261114 backup and baseline recheck logs"),
 "2026-11-20": ("chore(placement)", "B04-2 dump probes, root-level chip/passive layout backups, verify_layout update"),
 "2026-11-21": ("feat(placement)", "final_sim_20261121 EDA export and frequency-scan data; placement spec and process-order updates"),
 "2026-11-22": ("chore(routing)", "route_b01 diagnostic dumps (B02 timing and per-board DRC snapshots)"),
 "2026-11-23": ("chore(routing)", "routing_batch runs and .b11_work autoroute batch outputs B01-B12"),
 "2026-11-24": ("chore(routing)", "routing_batch bulk run outputs across B04-B13 groups"),
 "2026-11-25": ("chore(routing)", "routing_batch applied/retry results and residual-rank analysis"),
 "2026-11-26": ("feat(split)", "begin split_rebuild_20261126: inventory, conn maps, gerber extraction; routing_batch applied fixes"),
 "2026-11-27": ("chore(split)", "split_rebuild B04 plan verification, before/after snapshots and reports"),
 "2026-11-28": ("chore(split)", "split_rebuild auth geometry, renumbering and audit_archive session logs"),
 "2026-11-29": ("chore(split)", "split_rebuild rechecks and arch analysis; full-project backup zip; eda_drc bridge update"),
 "2026-11-30": ("chore(split)", "split_rebuild rename/dump tooling and Simulation3 bring-up"),
 "2026-12-01": ("chore(sim)", "Simulation3 bulk run data and B01 routing workspace (b1 plans, movers)"),
 "2026-12-02": ("chore(route)", "B04R all-boards and B05R routing workspaces: dumps, plans, apply traces"),
 "2026-12-03": ("chore(route)", "B05R routing continuation plus work/ repair experiments and Simulation3 runs"),
 "2026-12-04": ("chore(route)", "work/ system-verify hybrid sim and repair batches; B05R routing continuation"),
 "2026-12-05": ("chore(route)", "route_20261205 write-batch outputs: per-board plan-apply chunks, DRC and save traces"),
 "2026-12-06": ("chore(route)", "route_20261205 write batch continued (IN PROGRESS at planning time - hold)"),
}
groups = collections.defaultdict(list)
for r in rows:
    dt = datetime.datetime.fromtimestamp(r["mtime"])
    key = "<6mo_ago" if r["mtime"] < CUTOFF6 else dt.strftime("%Y-%m-%d")
    groups[key].append(r)
manifest = {}
lines = []
lines.append("# Commit grouping plan — 36K uncommitted changes by mtime")
lines.append("")
lines.append(f"Generated: {datetime.datetime.now().isoformat()}  |  Repo: D:/Document/tempPrj/74Series-CNN (branch main, no push)")
lines.append(f"Total files in scope (`git ls-files -m -o --exclude-standard`): {len(rows)}")
lines.append(f"Six-month cutoff: {datetime.datetime.fromtimestamp(CUTOFF6).date()} — files older than that: {len(groups.get('<6mo_ago',[]))} (earliest file overall: {datetime.datetime.fromtimestamp(rows[0]['mtime']).date()}). The >6-month bucket is EMPTY; no clamped-date commit is needed.")
lines.append("Rule: one commit per calendar day of mtime; commit AUTHOR_DATE and COMMITTER_DATE = the day's last file mtime (+0800).")
lines.append("Tracked-modified files (5) join the group of their mtime day: BOARD_PROCESS_ORDER.json, CHIP_PLACEMENT_SPEC.md, SUBAGENT_PROMPT_TEMPLATE.md (2026-11-21), tools/verify_layout.py (2026-11-20), tools/eda_drc.py (2026-11-29).")
lines.append(".gitignore'd files (3590: __pycache__/*.pyc/.zcode/Cache) are out of scope and stay uncommitted.")
lines.append("")
lines.append("## Groups (chronological)")
lines.append("")
lines.append("| # | Day | Files | Size MB | Commit date (last mtime) | Top dirs | Commit subject (en-US) |")
lines.append("|---|---|---|---|---|---|---|")
n=0
for day in sorted(groups):
    g = groups[day]; n+=1
    size = sum(r["size"] for r in g)/1e6
    last = datetime.datetime.fromtimestamp(max(r["mtime"] for r in g)).strftime("%Y-%m-%d %H:%M:%S")
    top = collections.Counter((r["path"].split('/')[0] if '/' in r["path"] else '(root)') for r in g).most_common(3)
    tops = ", ".join(f"{k}:{v}" for k,v in top)
    typ, subj = MSGS.get(day, ("chore", "mtime group "+day))
    lines.append(f"| {n} | {day} | {len(g)} | {size:.1f} | {last} | {tops} | `{typ}: {subj}` |")
    manifest[day] = {"files":[r["path"] for r in g], "count":len(g), "bytes":sum(r["size"] for r in g),
                      "commit_date":last, "subject":f"{typ}: {subj}"}
lines.append("")
# bulk analysis
def cat(p):
    if p.startswith(".work_20261128/audit_archive/"): return "audit_archive jsonl/logs"
    if p.endswith((".tar.gz",".zip",".epro2")): return "backup archives (tar/zip/epro2)"
    if p.endswith(".epru"): return "EDA project files (.epru)"
    if "/work/" in p or p.startswith("work/"): return "work/ outputs"
    if p.endswith(".qdb") or p.endswith(".qpg") or p.endswith(".qtl"): return "simulator DBs (.qdb/.qpg/.qtl)"
    return "other"
cats = collections.Counter(); catb = collections.Counter()
for r in rows:
    c = cat(r["path"]); cats[c]+=1; catb[c]+=r["size"]
lines.append("## Bulk categories (decision needed before executing)")
lines.append("")
lines.append("| Category | Files | MB | Recommendation |")
lines.append("|---|---|---|---|")
rec = {"audit_archive jsonl/logs":"EXCLUDE candidate — regenerable session logs, single files up to 2.0 GB",
 "backup archives (tar/zip/epro2)":"decide — project backups; committing puts ~250 MB in history forever",
 "EDA project files (.epru)":"KEEP candidate — real project data (178 MB single file)",
 "work/ outputs":"mixed code+outputs — keep by day as planned",
 "simulator DBs (.qdb/.qpg/.qtl)":"decide — generated sim databases",
 "other":"keep"}
for c in cats:
    lines.append(f"| {c} | {cats[c]} | {catb[c]/1e6:.1f} | {rec.get(c,'')} |")
big = sorted(rows, key=lambda r:-r["size"])[:12]
lines.append("")
lines.append("Largest single files:")
for r in big:
    lines.append(f"- {r['size']/1e6:.1f} MB  `{r['path']}`")
lines.append("")
lines.append("## Execution blockers / notes")
lines.append("1. ACTIVE EDA WRITER at planning time: `work/queue_write.py -> writer.py -> apply_all.py -> apply_plan.py` writing B09A_FC2_b9 (started 2026-12-06 00:02). Per AGENTS.md E6/K99, do not run heavy git IO during EDA writes. The 2026-12-06 group is still growing — hold it until the writer finishes, then re-scan that day.")
lines.append("2. Groups dated before HEAD (42b3360, 2026-11-20 15:12) will carry earlier author dates than their parent — expected under mtime backdating; git history order stays topological.")
lines.append("3. Full-scope execution adds ~10.5 GB to the object store (current pack: 364 MB). Excluding audit_archive alone removes ~5.3 GB. History bloat is effectively irreversible without a rewrite.")
lines.append("4. No push (per instruction). No EDA commands are involved in execution; only `git add`/`git commit` with explicit paths per group.")
lines.append("5. After execution: re-run `git ls-files -m -o --exclude-standard` (expect only .work_commit_plan_20261206 + held 2026-12-06 tail), verify `git log --format` dates/counts against groups.json.")
lines.append("")
lines.append("## Execution sketch (per group, after unblock)")
lines.append("```")
lines.append("git add -- <paths from groups.json[day].files>   # explicit list, never `git add -A`")
lines.append('GIT_AUTHOR_DATE="<day last mtime> +0800" GIT_COMMITTER_DATE="<same>" git commit -m "<subject>"')
lines.append("```")
with open(".work_commit_plan_20261206/PLAN.md","w",encoding="utf-8") as fh:
    fh.write("\n".join(lines)+"\n")
with open(".work_commit_plan_20261206/groups.json","w",encoding="utf-8") as fh:
    json.dump(manifest, fh)
print("\n".join(lines))
print("WROTE PLAN.md groups.json")
