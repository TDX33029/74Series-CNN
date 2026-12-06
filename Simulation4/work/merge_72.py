# -*- coding: utf-8 -*-
"""Merge the 2026-12-06 official-bridge Protel2 netlists into a 72-board model.

Scope (user decision 2026-12-06): B13_LUT_REF is an isolated board with no
seam / header nets other than the power rails, so it is EXCLUDED from the
joint simulation.  72 boards = 73 exported - B13.

Merge rules (same core as Simulation3/merge_joint_current.py):
  - hierarchical names ("/Bxx_...") and plain names (CLK, DATA0, ...) and the
    power rails (GND/+5V/+VLED/+3V3): merged globally by name, key "G::<name>"
  - "$..." and "AUTO_..." names: board-local, key "<board>::<name>"
    (307 AUTO_ + 110 $ names are reused across boards; merging them globally
    would short unrelated logic -- measured 2026-12-06)
  - pin key: "<board>|<ref>.<pin>"

Output: Simulation4/work/merged_72.json
"""
import hashlib
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NETDIR = os.path.join(ROOT, "netlists", "20261206-031426-B05-B10-latest")
OUT = os.path.join(ROOT, "Simulation4", "work", "merged_72.json")
EXCLUDE = ("B13A_LUT_REF_b1",)
sys.path.insert(0, os.path.join(ROOT, "Simulation3"))
from merge_export import parse_protel2  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def module_of(board):
    for pre, mod in (("B01A", "B01"), ("B02A", "B02"), ("B03A", "B03"),
                     ("B04R", "B04R"), ("B05A", "B05"), ("B06A", "B06"),
                     ("B07A", "B07"), ("B08A", "B08"), ("B09A", "B09"),
                     ("B10A", "B10"), ("B11A", "B11"), ("B12A", "B12"),
                     ("B13A", "B13")):
        if board.startswith(pre):
            return mod
    return board[:3]


def main():
    index = json.load(open(os.path.join(NETDIR, "INDEX.json"), encoding="utf-8"))
    files = [r for r in index["boards"] if r["board"] not in EXCLUDE]
    if len(files) != 72:
        raise SystemExit("expected 72 boards after excluding %s, got %d"
                         % (EXCLUDE, len(files)))

    comps, nets, pin_net = {}, {}, {}
    manifest = []
    parttypes = Counter()
    for rec in files:
        board = rec["board"]
        path = os.path.join(NETDIR, rec["file"])
        if not os.path.exists(path):
            raise SystemExit("missing netlist " + path)
        if rec.get("sha256") and sha256(path) != rec["sha256"]:
            raise SystemExit("sha256 mismatch " + board)
        manifest.append({
            "board": board, "file": rec["file"], "module": module_of(board),
            "bytes": os.path.getsize(path), "sha256": rec.get("sha256", ""),
            "components": rec.get("components"), "nets": rec.get("nets"),
            "format": rec.get("format"),
        })
        bc, bn = parse_protel2(path)
        if not bc or not bn:
            raise SystemExit("empty parse %s (comps=%d nets=%d)"
                             % (board, len(bc), len(bn)))
        mod = module_of(board)
        for ref, c in bc.items():
            q = "%s|%s" % (board, ref)
            if q in comps:
                raise SystemExit("duplicate comp %s" % q)
            comps[q] = dict(c, board=board, module=mod, ref=ref)
            parttypes[c.get("parttype", "")] += 1
        for name, pins in bn.items():
            key = ("%s::%s" % (board, name)) if name.startswith(("$", "AUTO_")) \
                else ("G::" + name)
            for r, p in pins:
                q = "%s|%s.%s" % (board, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s %s %s"
                                     % (q, pin_net[q], key))
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    bare = Counter(k.split("|", 1)[1] for k in comps)
    missing_pt = sorted(k for k, v in comps.items() if not v.get("parttype"))
    single_global = sorted(k for k, v in nets.items()
                           if k.startswith("G::") and len(v) < 2)
    single_local = sorted(k for k, v in nets.items()
                          if not k.startswith("G::") and len(v) < 2)

    # seam audit: for every adjacent board pair inside a module, the J2/J4
    # (upper board) and J1/J3 (lower board) net-name sets must be identical.
    boards_by_mod = {}
    for rec in manifest:
        boards_by_mod.setdefault(rec["module"], []).append(rec["board"])
    module_board_nets = {}
    for rec in manifest:
        bc, bn = parse_protel2(os.path.join(NETDIR, rec["file"]))
        module_board_nets[rec["board"]] = bn
    POWER = {"GND", "+5V", "+VLED"}
    seams = []
    for mod, bs in boards_by_mod.items():
        # B04R stacks over the 64p backplane (J1 only); it has no 30p J1..J4
        # seam, so the 30p seam rule does not apply.  B01/B02/B11/B12 are
        # single- or two-board modules joined by named nets.
        if mod in ("B01", "B02", "B04R", "B11", "B12"):
            continue
        bs = sorted(bs, key=lambda b: (
            int("".join(ch for ch in b.rsplit("_b", 1)[-1] if ch.isdigit())
                or "".join(ch for ch in b.rsplit("-", 1)[-1] if ch.isdigit()) or 0),
            b))
        for i, (a, b) in enumerate(zip(bs, bs[1:])):
            up = {"J3", "J4"} if i == 0 else {"J2", "J4"}
            lo = {"J1", "J2"} if i == len(bs) - 2 else {"J1", "J3"}
            na = {n for n, pins in module_board_nets[a].items()
                  if n not in POWER and any(r in up for r, _ in pins)}
            nb = {n for n, pins in module_board_nets[b].items()
                  if n not in POWER and any(r in lo for r, _ in pins)}
            seams.append({
                "module": mod, "upper": a, "lower": b,
                "upper_conns": sorted(up), "lower_conns": sorted(lo),
                "n_upper": len(na), "n_lower": len(nb),
                "only_upper": sorted(na - nb), "only_lower": sorted(nb - na),
                "match": na == nb,
            })

    out = {
        "meta": {
            "source": "netlists/20261206-031426-B05-B10-latest (72 boards, Protel2, official bridge)",
            "excluded": list(EXCLUDE),
            "boards": len(files),
            "rule": "direct global by name; $/AUTO_ board-local; key board|ref.pin",
            "manifest": manifest,
            "single_global_nets": len(single_global),
            "single_local_nets": len(single_local),
            "missing_parttype": missing_pt[:50],
            "parttype_kinds": len(parttypes),
            "seams": seams,
        },
        "comps": comps,
        "dup_refs": sorted(r for r, c in bare.items() if c > 1),
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
        "single_global": single_global,
        "single_local": single_local,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    bad = [s for s in seams if not s["match"]]
    print("boards %d  comps %d  dup_refs %d  nets %d  pins %d"
          % (len(files), len(comps), len(out["dup_refs"]), len(nets), len(pin_net)))
    print("global nets %d  local nets %d  parttype kinds %d  missing_parttype %d"
          % (sum(1 for k in nets if k.startswith("G::")),
             sum(1 for k in nets if not k.startswith("G::")),
             len(parttypes), len(missing_pt)))
    print("single-pin global nets %d  single-pin local nets %d"
          % (len(single_global), len(single_local)))
    print("seams %d  matched %d  mismatched %d"
          % (len(seams), len(seams) - len(bad), len(bad)))
    for s in bad:
        print("  SEAM MISMATCH %s %s->%s only_up=%d only_dn=%d"
              % (s["module"], s["upper"], s["lower"],
                 len(s["only_upper"]), len(s["only_lower"])))
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
