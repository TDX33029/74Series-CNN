# B04-2_CONV1 — Layout Fix (DIP column shift) Report

- Board: **B04-2_CONV1**, PCB doc uuid `1595c28f09776867`
- Project: 74CNN-BRD (`86c1d8c59be2462ebb49fab075a5c297`)
- EDA window: `82798c43-57a2-405b-922c-949f14824c55`
- Board snapshot timestamp: 2026-11-25T16:08Z … 2026-11-26 (see dumps)
- Scope: **this board only**. No other board was touched.

## 1. Copper baseline restore (step 1)

Live `pcb dump --include-copper` at task start already reported **0 line / 0 via / 0 region / 0 pour / 0 fill** —
the previous agent's 663 segments + 68 vias had already been ripped up. No rip-up command was needed.
Confirmed by `_pre_move_backup.json`, `_baseline_zero_fresh.json` (both copper 0) and by DRC at that instant.

| | Lines | Vias | Regions | Pours |
|---|---|---|---|---|
| Task start (live dump) | 0 | 0 | 0 | 0 |
| After save + doc reload + fresh dump | 0 | 0 | 0 | 0 |

Save → document reload → fresh dump → DRC were run before any component was moved.
Baseline DRC at zero copper: **Clearance 151 + Connection 716 = 867** (all 151 clearance items are `TH Pad to TH Pad`).
Previous agent's record of "243 = 151 + 69 TearDrop + 23 Hole to TearDrop" no longer reproduces:
the tear-drop primitives are gone from the live board, so the current baseline is 151.

## 2. Column shift applied (step 2)

Source of truth: `tools/routing_batch/plans/B04-2_CONV1/dip_shifts.json` (25 entries).
`J20302` has `dx=0` and was deliberately **not** moved (fixed object).

Applied with `easyeda pcb modify --id <pid> --patch '{"x":…,"y":…}'` (anchor semantics), patch JSON passed
through Python `subprocess` argv, one call per part, sorted by `col` then designator.
Every part was re-read from `easyeda pcb list --include-bbox` after the write; all 24 readbacks matched the
target anchor to <0.5 mil (`_move_journal.json`, `verified: true` from the CLI as well).

| Ref | col | old x | new x | new y | dx | readback |
|---|---|---|---|---|---|---|
| U7049 | 1 | 371.211 | 380.000 | -515.845 | +8.789 | ok |
| U7052 | 1 | 371.211 | 380.000 | -1539.035 | +8.789 | ok |
| U7053 | 1 | 371.211 | 380.000 | -2562.225 | +8.789 | ok |
| U7054 | 2 | 758.172 | 778.000 | -515.845 | +19.828 | ok |
| U7059 | 2 | 758.172 | 778.000 | -1539.035 | +19.828 | ok |
| U7060 | 2 | 758.172 | 778.000 | -2562.225 | +19.828 | ok |
| U7051 | 3 | 1129.283 | 1326.000 | -407.575 | +196.717 | ok |
| U7055 | 3 | 1129.283 | 1326.000 | -1214.225 | +196.717 | ok |
| U7056 | 3 | 1129.283 | 1326.000 | -2020.875 | +196.717 | ok |
| U7057 | 3 | 1129.283 | 1326.000 | -2827.525 | +196.717 | ok |
| U7058 | 4 | 1484.544 | 1858.000 | -407.575 | +373.456 | ok |
| U7061 | 4 | 1484.544 | 1858.000 | -1214.225 | +373.456 | ok |
| U7062 | 4 | 1484.544 | 1858.000 | -2020.875 | +373.456 | ok |
| U7063 | 4 | 1484.544 | 1858.000 | -2827.525 | +373.456 | ok |
| U7077 | 5 | 2005.956 | 2394.000 | -734.345 | +388.044 | ok |
| U7078 | 5 | 2005.956 | 2394.000 | -2194.535 | +388.044 | ok |
| U7079 | 6 | 2693.517 | 2768.000 | -734.345 | +74.483 | ok |
| U7080 | 6 | 2693.517 | 2768.000 | -2194.535 | +74.483 | ok |
| U7064 | 7 | 3220.028 | 3142.000 | -407.575 | -78.028 | ok |
| U7067 | 7 | 3220.028 | 3142.000 | -1214.225 | -78.028 | ok |
| U7085 | 7 | 3220.028 | 3142.000 | -2009.065 | -78.028 | ok |
| U7086 | 8 | 3585.489 | 3540.000 | -395.765 | -45.489 | ok |
| U7087 | 8 | 3585.489 | 3540.000 | -1178.795 | -45.489 | ok |
| U7088 | 8 | 3585.489 | 3540.000 | -1961.825 | -45.489 | ok |

Y was never changed (all dy = 0.000), rotation and layer untouched (all rot=90, layer=1).

### 2.1 One additional DIP had to be moved: U7186

After the 24 planned moves, DRC still showed **36 clearance violations**, every one of them between
**U7080 (column 6, x=2768)** and **U7186**. Root cause: `dip_shifts.json` contains 25 entries but the board has
**26** DIPs. `U7186` (SN74HC86N, DIP-14) sits in **column 7** at the *old* column-7 x = 3220.028 together with
U7064/U7067/U7085 — the plan shifted those three to 3142 but omitted U7186, leaving it 78.028 mil too far right,
directly on top of column-6 land.

`U7186` is a DIP IC of exactly the class the task authorises (the plan's own column-7 dx = −78.028). It was moved
`3220.028 → 3142.000` (same y = −2796.030). This matches the B06-2 reference layout, where the analogous
DIP-14 U8186 sits at x = 3142.0. After that move DRC clearance went to **0**.

- Before this single extra move: Clearance 36 (9 TH-pad-to-TH-pad + 18 hole-to-TH-pad + 9 hole-to-hole, all U7080↔U7186)
- After: Clearance **0**

Fixed objects were **not** touched: all 83 non-DIP components (LED ×30, Q ×15, R ×32, RP, J20302) have identical
x/y/rotation/layer before vs after. Outline bbox is bit-identical before vs after.
Command used: `easyeda pcb modify --id 0585a575e129f361 --patch '{"x":3142.0,"y":-2796.03}'`, `verified: true`.

## 3. Layout verification (step 3)

Chain: `pcb save` → `doc reload` → fresh `pcb dump --include-copper` → `pcb drc --json`.

| Metric | Before moves | After 24 moves | After U7186 move (final) |
|---|---|---|---|
| Clearance Error | **151** | 36 | **0** |
| Connection Error (pads) | 716 | 716 | 716 |
| Total | 867 | 752 | 716 |
| Copper lines / vias | 0 / 0 | 0 / 0 | 0 / 0 |

Clearance breakdown:
- Baseline: 151 × `TH Pad to TH Pad`
- After 24 planned moves: 9 `TH Pad to TH Pad` + 18 `Hole to TH Pad` + 9 `Hole to Hole` (all U7080↔U7186)
- Final: none

Connection Error 716 splits into 579 signal pads across 223 signal nets and 137 power pads (GND 81, +5V 34, +VLED 22).
Power nets are user-owned per iron rule 11 and are not counted against this agent.

Independent checks on the fresh dump `_layout_after_dump.json`:
- `check_all_overlap.py` (converted dump, real DSN rect 0…3937.01 × −3228.35…0): **PASS — 0 device overlaps,
  0 pad overlaps, 0 out-of-board** (`layout_fix/_overlap_check.log`).
- Offline pad-clearance model calibrated to reproduce the official DRC 1:1 on this board: **0** pad pairs < 5.98 mil.
- All 718 pads inside the real DSN rectangle with ≥11.8 mil edge margin; max pad x = 3897 (< 3937.01), min pad y = −3177.5 (> −3228.35).
- Final DIP columns: x = 380, 778, 1326, 1858, 2394, 2768, 3142, 3540 — identical to the verified B06-2 column set.

## 4. Evidence paths

- Pre-move backup: `tools/routing_batch/applied/B04-2_CONV1/layout_fix/_before_moves.json`
- Live snapshot at task start: `tools/routing_batch/applied/B04-2_CONV1/_pre_move_backup.json`
- Zero-copper fresh dump + DRC: `…/_baseline_zero_fresh.json`, `…/_baseline_zero_fresh_drc.json`
- Move journal (per-part target/readback): `tools/routing_batch/applied/B04-2_CONV1/layout_fix/_move_journal.json`
- After-24-moves dump + DRC: `…/layout_fix/_after_moves_dump.json`, `…/_after_moves_drc.json`
- Final layout dump + raw DRC: `…/_layout_after_dump.json`, `…/_layout_after_drc.json`
- Overlap check: `…/layout_fix/_overlap_check.log`
- Apply script: `tools/routing_batch/applied/B04-2_CONV1/layout_fix/apply_dip_shifts.py`
- DSN export (real outline): `.easyeda/artifacts/20261126-003340-pcb_dsn-02cddb36.dsn`

## 5. Exceptions / notes

1. `dip_shifts.json` **omits U7186**, a column-7 DIP. It had to be moved by the same column dx for the layout to
   become clearance-clean; documented above. Nothing else outside the 25-entry list was moved.
2. The baseline recorded by the previous agent (243 clearance incl. TearDrop) is stale — the tear-drop primitives
   are no longer on the board, so the reproducible baseline here is 151.
3. The dump's outline is an AABB (`format: unexpected-start:R`) 5 mil larger per side than the true DSN rectangle;
   all clearance/edge maths above use the true DSN rectangle as well as the dump bbox, both clean.
4. Copper is intentionally 0 at the end of this phase — routing is re-planned from scratch for the new layout.
