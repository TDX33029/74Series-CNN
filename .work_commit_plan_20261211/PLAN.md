# Commit grouping plan v2 — 65K uncommitted changes by modification time

Generated: 2026-12-11 (planning only — **nothing committed**, per user instruction "现在开始规划但是不要提交")
Repo: `D:/Document/tempPrj/74Series-CNN`, branch `main`, HEAD `42b3360` (2026-11-20) — **no push**
Supersedes: `.work_commit_plan_20261206/PLAN.md` (the 36K plan; kept for reference)

## Scope facts (measured 2026-12-11 12:49, full rescan)

- Scope: `git ls-files -m -o --exclude-standard` = **65,236 files** (65,229 untracked + 5 tracked-modified + 2 plan scratch files written by the scanner itself). Total size **~17,993 MB**.
- Time span: **2026-06-21 → 2026-12-11**, 28 distinct days. Growth since the 2026-12-06 scan (+28,840 files): `.work_route_20261205` write batches (12-07 alone: 12,697 files), `Simulation4`/`Simulation5`, `cloud/`, `netlists/`, `Manufacture/`, `reports/`, `.work_newvec/`.
- **Six-month cutoff = 2026-06-12.** Raw scan found exactly **3 files older than the cutoff** — all inside the excluded EDA cache backup (below): `eda_cache_bak_20261208/Session_Storage/` LOCK (2026-06-21), CURRENT (2026-06-21), `000005.ldb` (2026-07-19). After exclusions the <6-month bucket is **empty**; no date-clamped commit is needed. (Had they been kept, the rule would have been one commit clamped to 2026-06-12.)
- Tracked-modified files (5) join their mtime-day group: `BOARD_PROCESS_ORDER.json`, `CHIP_PLACEMENT_SPEC.md`, `SUBAGENT_PROMPT_TEMPLATE.md` (2026-11-21); `tools/verify_layout.py` (2026-11-20); `tools/eda_drc.py` (2026-11-29). `AGENTS.md` itself is untracked (mtime 2026-12-11) and lands in the held today-group.

## Exclusions (user decisions 2026-12-11, plus 2026-12-06 audit decision carried over)

| Prefix | Files | Size | Reason |
|---|---|---|---|
| `.work_20261128/audit_archive/` | 10 | 5,184 MB | Session jsonl logs; single file up to 2,003.6 MB. Regenerable. (2026-12-06 decision) |
| `.work_route_20261205/eda_cache_bak_20261208/` | 7,260 | 2,686 MB | Chromium-style EDA cache backup (Service_Worker 7,053, GPU/Dawn/Code caches). Contains all 3 pre-cutoff files. |
| `.work_route_20261205/eda_cache_bak_20261209/` | 3,855 | 2,444 MB | Same, newer snapshot. |
| `.cloud_creds/` | 4 | 1.4 MB | `xc7a75t.key` private key, `ssh_config`, `job.tgz`, `setup.slurm` — secrets must not enter git history. Recommend adding `.cloud_creds/` to `.gitignore` at execution time (not done in this plan). |
| **Total excluded** | **11,129** | **10,315 MB** | |
| **Kept for commit** | **54,093** | **7,670 MB** | Ready now (excl. held 12-11): 52,431 files, 7,269 MB |

Everything else is committed, including backup archives (`.tar.gz`/`.zip`/`.epro2`), simulator DBs (`.qdb/.qpg/.qtl`) and 318 `.epru` project files (477 MB; largest kept file: `tools/split_rebuild_20261126/.work/epru_x/74CNN-BRD.epru` 178.3 MB).

## Grouping rule (unchanged from v1)

- One commit per calendar day of file mtime → **26 groups** (25 READY + 1 HELD).
- `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` = that day's **last file mtime, +0800**.
- Subjects in **en-US**, conventional style.
- Staging via `git add --pathspec-from-file` with explicit per-day lists (never `git add -A`). Executor generated but **not run**: `.work_commit_plan_20261211/execute_commits.py` + `groups_v2.json`.

## Groups (chronological)

| # | Day | Files | Size MB | Commit date = last mtime | Commit subject (en-US) |
|---|---|---|---|---|---|
| 1 | 2026-11-08 | 12 | 0.1 | 2026-11-08 14:18:10 | `chore(sim): snapshot sandbox RTL co-simulation harness (tb_cnn74, audit_structure, diff_netlist)` |
| 2 | 2026-11-12 | 357 | 39.1 | 2026-11-12 23:59:36 | `chore(sim): sandbox co-simulation session 2: EDA vector runs, cnn74_top revisions, B13 LUT netlist batch data, .work_image weight hexes` |
| 3 | 2026-11-13 | 200 | 3.3 | 2026-11-13 03:23:55 | `chore(sim): sandbox co-simulation logs and top-level RTL revisions; .work_image update` |
| 4 | 2026-11-14 | 1198 | 326.5 | 2026-11-14 14:36:16 | `chore(sim): sandbox_equiv tree snapshot with 20261114 backup and baseline recheck logs` |
| 5 | 2026-11-20 | 493 | 8.5 | 2026-11-20 23:59:52 | `chore(placement): B04-2 dump probes, root-level chip/passive layout backups, verify_layout update` |
| 6 | 2026-11-21 | 2821 | 334.8 | 2026-11-21 23:33:14 | `feat(placement): final_sim_20261121 EDA export and frequency-scan data; placement spec and process-order updates` |
| 7 | 2026-11-22 | 1190 | 263.9 | 2026-11-22 23:26:44 | `chore(routing): route_b01 diagnostic dumps (B02 timing and per-board DRC snapshots)` |
| 8 | 2026-11-23 | 2039 | 621.1 | 2026-11-23 23:57:41 | `chore(routing): routing_batch runs and .b11_work autoroute batch outputs B01-B12` |
| 9 | 2026-11-24 | 3281 | 348.3 | 2026-11-24 23:45:44 | `chore(routing): routing_batch bulk run outputs across B04-B13 groups` |
| 10 | 2026-11-25 | 3381 | 219.2 | 2026-11-25 23:58:33 | `chore(routing): routing_batch applied/retry results and residual-rank analysis` |
| 11 | 2026-11-26 | 4498 | 835.2 | 2026-11-26 23:34:23 | `feat(split): begin split_rebuild_20261126: inventory, conn maps, gerber extraction; routing_batch applied fixes` |
| 12 | 2026-11-27 | 615 | 47.8 | 2026-11-27 23:46:04 | `chore(split): split_rebuild B04 plan verification, before/after snapshots and reports` |
| 13 | 2026-11-28 | 3195 | 953.2 | 2026-11-28 23:22:08 | `chore(split): split_rebuild auth geometry, renumbering and B04R workspace; ENGINE_BACKUP archives` |
| 14 | 2026-11-29 | 1215 | 266.6 | 2026-11-29 23:59:40 | `chore(split): split_rebuild rechecks and arch analysis; full-project backup zip; eda_drc bridge update` |
| 15 | 2026-11-30 | 1258 | 62.7 | 2026-11-30 23:59:13 | `chore(split): split_rebuild rename/dump tooling and Simulation3 bring-up` |
| 16 | 2026-12-01 | 923 | 404.0 | 2026-12-01 23:51:01 | `chore(sim): Simulation3 bulk run data, ORIG_B04_PARSE project file and B01 routing workspace (b1 plans, movers)` |
| 17 | 2026-12-02 | 1537 | 90.1 | 2026-12-02 23:57:51 | `chore(route): B04R all-boards and B05R routing workspaces: dumps, plans, apply traces` |
| 18 | 2026-12-03 | 1873 | 121.4 | 2026-12-03 23:59:51 | `chore(route): B05R routing continuation plus work/ repair experiments and Simulation3 runs` |
| 19 | 2026-12-04 | 2503 | 194.9 | 2026-12-04 23:59:56 | `chore(route): work/ system-verify hybrid sim and repair batches; B05R routing continuation` |
| 20 | 2026-12-05 | 3803 | 264.3 | 2026-12-05 23:52:22 | `chore(route): route_20261205 write-batch outputs: per-board plan-apply chunks, DRC and save traces; cloud job dumps` |
| 21 | 2026-12-06 | 4984 | 287.9 | 2026-12-06 23:59:58 | `chore(route): route_20261205 batch outputs and out_bak snapshots; Simulation4 latest73 merge; netlists/ B05-B10 snapshot` |
| 22 | 2026-12-07 | 5994 | 308.0 | 2026-12-07 23:58:18 | `chore(route): route_20261205 pour and cloud_v2 batches; Simulation5 bring-up with work_lib databases` |
| 23 | 2026-12-08 | 1949 | 487.0 | 2026-12-08 23:59:46 | `chore(route): route_20261205 finish/cloud_out/pour_q4/q4_power batches; B04R5 root-level apply traces; reports/ board exports` |
| 24 | 2026-12-09 | 1608 | 441.2 | 2026-12-09 23:49:35 | `chore(route): route_20261205 bridge sweeps and out_all batch; daemon health traces at repo root` |
| 25 | 2026-12-10 | 1504 | 339.4 | 2026-12-10 23:50:04 | `chore(route): route_20261205 bridge/out_all continuation and dumps_now refresh; Manufacture/ board images` |
| 26 | 2026-12-11 | HELD | 400.9* | (re-scan) | `chore(route): route_20261205 out_all/bridge/dumps_now sweep; Simulation5 runs and .work_newvec vectors; AGENTS.md` — **HELD** |

Totals: READY groups 1–25 = **52,431 files, 7,269 MB**. Group 26 (2026-12-11) held: 1,662 files (400.9 MB) at scan time, still landing (last file 11:11:54, scan at 12:49).

Note: groups 20–23 counts already exclude the `eda_cache_bak` files that fall on those days (e.g. 12-07: 12,697 raw → 5,994 kept; 12-08: 6,176 raw → 1,949 kept).

## Risks / notes for execution

1. **No EDA writer running at scan time** (verified: python processes are unrelated http servers; `.work_route_20261205/writer.pid` gone). The v1 blocker is lifted, but the 12-11 group is still growing (bridge sweeps landing until 11:11) and must be re-scanned right before its commit.
2. **Backdated history**: groups 1–4 predate HEAD `42b3360` (2026-11-20 15:12) — author dates earlier than parent, topological order intact.
3. **Repository growth**: +7.7 GB objects (current pack 364 MB). Exclusions cut the worst case from ~18 GB to 7.7 GB; still effectively irreversible without a history rewrite. No push per instruction.
4. **Secrets**: `.cloud_creds/` excluded. At execution, optionally add it (and the two cache dirs) to `.gitignore` so they stop showing as untracked noise — a deliberate separate commit, not part of the 26 groups.
5. **Plan scratch dirs** (`.work_commit_plan_20261206/`, `.work_commit_plan_20261211/`) stay uncommitted unless a 27th `chore(plan)` commit is wanted.

## Post-execution verification checklist

- `git log --format='%ad %s' --date=iso` — 26 new commits, dates match the table, subjects en-US.
- `git ls-files -m -o --exclude-standard` — expect only: 11,129 excluded files, the two plan dirs, and any post-scan 12-11 tail.
- `git show --stat` spot-checks: groups 11 & 13 (largest), group 5/6/14 (tracked-modified files), group 21 (must NOT contain `.cloud_creds/`).
- `git status` ahead-of-origin only; **no push**.

## Files produced by this planning pass

`.work_commit_plan_20261211/`: `PLAN.md` (this file), `groups_v2.json` (per-day lists/dates/subjects), `execute_commits.py` (generated, **not run**), `scan_v2.py`, `detail.py`, `make_plan_v2.py`, `scan_rows.json`, `scan.txt`, `detail.txt`, `plan_out.txt`.
