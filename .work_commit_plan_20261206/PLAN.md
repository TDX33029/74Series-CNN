# Commit grouping plan — 36K uncommitted changes by modification time

Generated: 2026-12-06 (planning only — **nothing committed yet**, per user instruction "先只交计划，我确认后再提交")
Repo: `D:/Document/tempPrj/74Series-CNN`, branch `main`, remote `origin` (github.com/TDX33029/74Series-CNN) — **no push**

## Scope facts (measured, not estimated)

- Scope: `git ls-files -m -o --exclude-standard` = **36,396 files** (36,388 untracked + 5 tracked-modified + plan scratch files created during scanning).
- Total size: **~10.53 GB**; plus gitignored 3,590 files (`__pycache__`, `*.pyc`, `.zcode/`, `Cache/_*`) which stay out of scope.
- **Six-month bucket is EMPTY**: cutoff = 2026-06-06; the earliest uncommitted file is 2026-11-08. No files predate six months, so no clamped-date commit is needed. All 21 groups below are real days.
- File span: **2026-11-08 05:19 → 2026-12-06 02:55**, 21 distinct days, biggest concentrations 2026-11-21 … 11-30 (`tools/`, `Simulation*`) and 2026-12-02 … 12-05 (routing workspaces).
- Tracked-modified files join their mtime-day group: `BOARD_PROCESS_ORDER.json`, `CHIP_PLACEMENT_SPEC.md`, `SUBAGENT_PROMPT_TEMPLATE.md` (2026-11-21); `tools/verify_layout.py` (2026-11-20); `tools/eda_drc.py` (2026-11-29).

## User decisions (2026-12-06)

1. **Exclude only `.work_20261128/audit_archive/*`** — 10 files, 5,184 MB (largest single file 2,003.6 MB `2026-11-27.jsonl`). Everything else, including 15 backup archives (299 MB), 32 simulator DBs (51 MB) and 318 `.epru` files (477 MB), is committed. Kept total: **36,384 files, 5,345 MB**.
2. **Plan first, execute after explicit confirmation.** No commits until the user says go.

## Grouping rule

- One commit per calendar day of file mtime (21 days → 21 commits).
- `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` = that day's **last file mtime, +0800** — so commit timestamps correspond to modification times, per instruction.
- Commit subjects in **en-US**, conventional style (see table).
- Execution stages files via `--pathspec-from-file` with explicit per-day lists (never `git add -A`), so nothing bleeds across groups. Executor already generated: `.work_commit_plan_20261206/execute_commits.py` + `groups_v2.json` (review before running).

## Groups (chronological) — v2, audit_archive excluded

| # | Day | Files | Size MB | Commit date = last mtime | Commit subject (en-US) |
|---|---|---|---|---|---|
| 1 | 2026-11-08 | 12 | 0.1 | 2026-11-08 14:18:10 | `chore(sim): snapshot sandbox RTL co-simulation harness (tb_cnn74, audit_structure, diff_netlist)` |
| 2 | 2026-11-12 | 299 | 38.9 | 2026-11-12 23:59:36 | `chore(sim): sandbox co-simulation session 2: EDA vector runs, cnn74_top revisions, B13 LUT netlist batch data` |
| 3 | 2026-11-13 | 144 | 3.0 | 2026-11-13 03:23:55 | `chore(sim): sandbox co-simulation logs and top-level RTL revisions` |
| 4 | 2026-11-14 | 1198 | 326.5 | 2026-11-14 14:36:16 | `chore(sim): sandbox_equiv tree snapshot with 20261114 backup and baseline recheck logs` |
| 5 | 2026-11-20 | 493 | 8.5 | 2026-11-20 23:59:52 | `chore(placement): B04-2 dump probes, root-level chip/passive layout backups, verify_layout update` |
| 6 | 2026-11-21 | 2821 | 334.8 | 2026-11-21 23:33:14 | `feat(placement): final_sim_20261121 EDA export and frequency-scan data; placement spec and process-order updates` |
| 7 | 2026-11-22 | 1190 | 263.9 | 2026-11-22 23:26:44 | `chore(routing): route_b01 diagnostic dumps (B02 timing and per-board DRC snapshots)` |
| 8 | 2026-11-23 | 2039 | 621.1 | 2026-11-23 23:57:41 | `chore(routing): routing_batch runs and .b11_work autoroute batch outputs B01-B12` |
| 9 | 2026-11-24 | 3281 | 348.3 | 2026-11-24 23:45:44 | `chore(routing): routing_batch bulk run outputs across B04-B13 groups` |
| 10 | 2026-11-25 | 3381 | 219.2 | 2026-11-25 23:58:33 | `chore(routing): routing_batch applied/retry results and residual-rank analysis` |
| 11 | 2026-11-26 | 4498 | 835.2 | 2026-11-26 23:34:23 | `feat(split): begin split_rebuild_20261126: inventory, conn maps, gerber extraction; routing_batch applied fixes` |
| 12 | 2026-11-27 | 615 | 47.8 | 2026-11-27 23:46:04 | `chore(split): split_rebuild B04 plan verification, before/after snapshots and reports` |
| 13 | 2026-11-28 | 3195 | 953.2 | 2026-11-28 23:22:08 | `chore(split): split_rebuild auth geometry, renumbering and audit_archive session logs` |
| 14 | 2026-11-29 | 1215 | 266.6 | 2026-11-29 23:59:40 | `chore(split): split_rebuild rechecks and arch analysis; full-project backup zip; eda_drc bridge update` |
| 15 | 2026-11-30 | 1259 | 62.7 | 2026-11-30 23:59:13 | `chore(split): split_rebuild rename/dump tooling and Simulation3 bring-up` |
| 16 | 2026-12-01 | 923 | 404.0 | 2026-12-01 23:51:01 | `chore(sim): Simulation3 bulk run data and B01 routing workspace (b1 plans, movers)` |
| 17 | 2026-12-02 | 1538 | 90.1 | 2026-12-02 23:57:51 | `chore(route): B04R all-boards and B05R routing workspaces: dumps, plans, apply traces` |
| 18 | 2026-12-03 | 1875 | 121.4 | 2026-12-03 23:59:51 | `chore(route): B05R routing continuation plus work/ repair experiments and Simulation3 runs` |
| 19 | 2026-12-04 | 2503 | 194.9 | 2026-12-04 23:59:56 | `chore(route): work/ system-verify hybrid sim and repair batches; B05R routing continuation` |
| 20 | 2026-12-05 | 3160 | 197.5 | 2026-12-05 23:52:22 | `chore(route): route_20261205 write-batch outputs: per-board plan-apply chunks, DRC and save traces` |
| 21 | 2026-12-06 | HELD | — | (re-scan) | `chore(route): route_20261205 write batch continued` — **HELD** |

Totals: READY groups 1–20 = **35,639 files, 5,338 MB**. Group 21 (2026-12-06) held: 745 files at scan time and still growing.

Note on group 13 subject: the directory name `audit_archive` remains in the subject text; only the 10 large payload files are excluded — the other 1,324 files under `.work_20261128/` that day are still committed.

## Blockers / risks at execution time

1. **Live EDA writer running**: `work/queue_write.py → writer.py (pid 24532) → apply_all.py → apply_plan.py` writing `B09A_FC2_b9` since 2026-12-06 00:02, files landing at 02:54+. Per project rules (AGENTS.md E6/K99: single EDA writer, routing/write concurrency ≤1), heavy `git add` IO (5.3 GB hashing) must not run concurrently — it risks CPU-starving the writer into `ACTION_BUSY` (K80/K99/K101). **Group 21 stays held until the writer exits; then that day is re-scanned before committing.**
2. **Backdated history**: groups 1–4 predate HEAD `42b3360` (2026-11-20 15:12). Their author/committer dates will be earlier than their parent's — normal for mtime correspondence; topological order is preserved, `git log` stays sane.
3. **Repository growth**: +5.3 GB of objects (current pack 364 MB). No push will be done, but any future clone/push carries this. Excluding audit_archive already halved the worst case; no further reduction without another user decision.
4. **Scratch files**: `.work_commit_plan_20261206/` itself (scan scripts, PLAN.md, groups*.json, executor) is uncommitted by design; decide at execution whether to add a 22nd `chore(plan)` commit for it or leave it untracked.

## After execution (verification checklist)

- `git log --format='%ad %d %s' --date=iso` — 21 new commits, dates match the table, subjects en-US.
- `git ls-files -m -o --exclude-standard` — expect only: 10 excluded audit_archive files, `.work_commit_plan_20261206/*`, and any post-scan 2026-12-06 tail.
- Per-group `git show --stat` spot-check on the largest groups (11, 13) and tracked-modified files landing in groups 5/6/14.
- Confirm `git status` shows ahead-of-origin only; **no push**.

## Files produced by this planning pass

- `PLAN.md` (this file), `groups.json` / `groups_v2.json` (per-day file lists + dates + subjects)
- `execute_commits.py` (generated executor — **not run**), `scan.py`, `scan2.py`, `make_plan.py`, `make_exec.py`, `scan_rows.json`
