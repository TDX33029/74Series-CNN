#!/usr/bin/env python
"""Offline validator for generated `sch compose` composition JSON.

Checks:
  (a) schema-required fields / basic structure against the compositionSchema
      in inventory/sch_compose_schema.json (pure-Python, no jsonschema needed)
  (b) every (ref, pin) of the split netlist appears in the composition with
      the correct net name
  (c) no ref appears twice, no component has duplicate pin numbers, and no
      connected net pin is left unassigned in connectivity.connections

Also verifies connectivity/geometry pin coordinate and net-name agreement and
that every connection references a real component/pin/net.

Usage:
  python -I validate_composition.py \
      --composition plans/B04-2A_CONV1/composition.json \
      --netlist split_netlists/B04-2A.txt \
      --schema inventory/sch_compose_schema.json
Exit code 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def parse_netlist(path):
    lines = open(path, encoding="utf-8-sig").read().splitlines()
    refs = []
    nets = []
    i = 0
    while i < len(lines):
        if lines[i] == "DESIGNATOR" and i + 1 < len(lines):
            refs.append(lines[i + 1].strip())
            i += 2
            continue
        if lines[i] == "(":
            name = lines[i + 1].strip() if i + 1 < len(lines) else ""
            pins = []
            j = i + 2
            while j < len(lines) and lines[j] != ")":
                tok = lines[j].split()
                if tok and "-" in tok[0]:
                    ref, num = tok[0].rsplit("-", 1)
                    pins.append((ref, num))
                j += 1
            nets.append((name, pins))
            i = j + 1
            continue
        i += 1
    return refs, nets


def basic_schema_checks(comp, schema, errors):
    cs = schema.get("compositionSchema", schema)
    props = cs.get("properties", {})

    def require(obj, fields, where):
        if not isinstance(obj, dict):
            errors.append("%s: expected object, got %s" % (where, type(obj).__name__))
            return
        for f in fields:
            if f not in obj:
                errors.append("%s: missing required field %r" % (where, f))

    require(comp, cs.get("required", []), "composition")
    if comp.get("schemaVersion") != 1:
        errors.append("composition.schemaVersion must be integer 1 (got %r)" % comp.get("schemaVersion"))
    for key in comp:
        if key not in props and cs.get("additionalProperties") is False:
            errors.append("composition: unexpected top-level field %r" % key)
    if "connectivity" not in comp:
        return
    cx = comp["connectivity"]
    cx_schema = props.get("connectivity", {})
    require(cx, cx_schema.get("required", []), "connectivity")
    if not isinstance(cx, dict):
        return
    if cx.get("schemaVersion") != "1.4":
        errors.append("connectivity.schemaVersion must be string '1.4' (got %r)" % cx.get("schemaVersion"))
    for key in cx:
        if key not in cx_schema.get("properties", {}) and cx_schema.get("additionalProperties") is False:
            errors.append("connectivity: unexpected field %r" % key)

    # sheet XOR paperless per allOf/if/then/else.
    if comp.get("paperless") is True:
        for k in ("sheet", "sheetBorder", "titleBlock"):
            if k in comp:
                errors.append("paperless:true forbids top-level %r" % k)
    else:
        sheet = comp.get("sheet")
        if not isinstance(sheet, dict):
            errors.append("non-paperless composition requires a sheet bbox object")
        else:
            for k in ("minX", "minY", "maxX", "maxY"):
                if not isinstance(sheet.get(k), (int, float)):
                    errors.append("sheet.%s must be a number" % k)

    for key in ("keepouts", "modules"):
        if not isinstance(comp.get(key), list):
            errors.append("composition.%s must be an array" % key)

    cprops = cx_schema.get("properties", {})
    comps = cx.get("components")
    if not isinstance(comps, list):
        errors.append("connectivity.components must be an array")
        comps = []
    comp_item = cprops.get("components", {}).get("items", {})
    for idx, c in enumerate(comps):
        where = "connectivity.components[%d]" % idx
        require(c, comp_item.get("required", []), where)
        if not isinstance(c, dict):
            continue
        for k in c:
            if k not in comp_item.get("properties", {}) and comp_item.get("additionalProperties") is False:
                errors.append("%s: unexpected field %r" % (where, k))
        if not isinstance(c.get("pins"), list):
            errors.append("%s.pins must be an array" % where)
        else:
            pin_item = comp_item.get("properties", {}).get("pins", {}).get("items", {})
            for pi, pin in enumerate(c["pins"]):
                if not isinstance(pin, dict) or "number" not in pin:
                    errors.append("%s.pins[%d]: missing number" % (where, pi))
                elif any(k not in pin_item.get("properties", {})
                         for k in pin if pin_item.get("additionalProperties") is False):
                    errors.append("%s.pins[%d]: unexpected field" % (where, pi))

    nets = cx.get("nets")
    if not isinstance(nets, list):
        errors.append("connectivity.nets must be an array")
        nets = []
    for idx, n in enumerate(nets):
        if not isinstance(n, dict) or "id" not in n:
            errors.append("connectivity.nets[%d]: missing id" % idx)

    conns = cx.get("connections")
    if not isinstance(conns, list):
        errors.append("connectivity.connections must be an array")
        conns = []
    conn_item = cprops.get("connections", {}).get("items", {})
    for idx, x in enumerate(conns):
        require(x, conn_item.get("required", []), "connectivity.connections[%d]" % idx)

    cxmods = cx.get("modules")
    if not isinstance(cxmods, list):
        errors.append("connectivity.modules must be an array")
        cxmods = []
    for idx, m in enumerate(cxmods):
        require(m, ["id", "name"], "connectivity.modules[%d]" % idx)

    gmods = comp.get("modules", [])
    gmod_item = cs.get("properties", {}).get("modules", {}).get("items", {})
    for idx, m in enumerate(gmods):
        require(m, gmod_item.get("required", ["id", "title", "placements", "wires", "flags"]),
                "modules[%d]" % idx)
        if not isinstance(m, dict):
            continue
        for key in ("placements", "wires", "flags"):
            if not isinstance(m.get(key), list):
                errors.append("modules[%d].%s must be an array" % (idx, key))
        p_item = gmod_item.get("properties", {}).get("placements", {}).get("items", {})
        for pi, p in enumerate(m.get("placements", [])):
            require(p, p_item.get("required", []), "modules[%d].placements[%d]" % (idx, pi))


def validate(comp_path, netlist_path, schema_path):
    errors = []
    comp = json.load(open(comp_path, encoding="utf-8"))
    schema = json.load(open(schema_path, encoding="utf-8"))
    basic_schema_checks(comp, schema, errors)

    cx = comp.get("connectivity", {})
    comps = cx.get("components", []) if isinstance(cx, dict) else []
    nets = cx.get("nets", []) if isinstance(cx, dict) else []
    conns = cx.get("connections", []) if isinstance(cx, dict) else []

    by_id = {}
    by_ref = defaultdict(list)
    for c in comps:
        if not isinstance(c, dict):
            continue
        cid = c.get("id")
        if cid in by_id:
            errors.append("duplicate component id %r" % cid)
        by_id[cid] = c
        by_ref[c.get("ref")].append(c)
    for ref, items in by_ref.items():
        if len(items) > 1:
            errors.append("duplicate component ref %r (%d times)" % (ref, len(items)))
        comp_pins = [str(p.get("number")) for p in items[0].get("pins", []) if isinstance(p, dict)]
        dup = [k for k, v in Counter(comp_pins).items() if v > 1]
        if dup:
            errors.append("component %r duplicate pin numbers %r" % (ref, dup))

    net_names = {}
    net_ids = set()
    for n in nets:
        if isinstance(n, dict):
            if n.get("id") in net_ids:
                errors.append("duplicate net id %r" % n.get("id"))
            net_ids.add(n.get("id"))
            if n.get("name"):
                net_names[n["id"]] = n["name"]

    # connection table: componentId+pinNumber -> net name
    assigned = {}
    conn_pins = set()
    for x in conns:
        if not isinstance(x, dict):
            continue
        key = (x.get("componentId"), str(x.get("pinNumber")))
        if key in assigned:
            errors.append("duplicate connection for %r pin %s" % key)
        assigned[key] = net_names.get(x.get("netId"), x.get("netId"))
        conn_pins.add(key)
        c = by_id.get(x.get("componentId"))
        if c is None:
            errors.append("connection references unknown componentId %r" % x.get("componentId"))
        elif str(x.get("pinNumber")) not in {str(p.get("number")) for p in c.get("pins", [])}:
            errors.append("connection references unknown pin %s on %r" % (x.get("pinNumber"), c.get("ref")))
        if x.get("netId") not in net_ids:
            errors.append("connection references unknown netId %r" % x.get("netId"))

    # netlist <-> composition
    nl_refs, nl_nets = parse_netlist(netlist_path)
    net_expected = []
    for name, pins in nl_nets:
        for ref, num in pins:
            net_expected.append((ref, num, name))
    for ref in nl_refs:
        if ref not in by_ref:
            errors.append("netlist ref %r missing from composition" % ref)
            continue
        comp_pins = {str(p.get("number")) for p in by_ref[ref][0].get("pins", [])}
        for r, num, name in net_expected:
            if r != ref:
                continue
            if num not in comp_pins:
                errors.append("netlist pin %s-%s missing from composition component pins" % (r, num))
            cid = by_ref[ref][0].get("id")
            actual = assigned.get((cid, num))
            if actual != name:
                errors.append("pin %s-%s: expected net %r, composition has %r" % (r, num, name, actual))

    # no unassigned net pins: every connected component pin must have a
    # connection; pins not in the netlist must not be connected or must be
    # explicitly NC (noConnected / connectionState unconnected).
    expected_by_ref = defaultdict(dict)
    for r, num, name in net_expected:
        expected_by_ref[r][num] = name
    connected_pins_in_comps = set()
    for c in comps:
        ref = c.get("ref")
        for p in c.get("pins", []):
            num = str(p.get("number"))
            key = (c.get("id"), num)
            if num in expected_by_ref.get(ref, {}):
                if key not in conn_pins:
                    errors.append("unassigned net pin %s-%s (net %r)" %
                                  (ref, num, expected_by_ref[ref][num]))
                connected_pins_in_comps.add(key)
            else:
                # Extra pin with a connection is an unassigned netlist pin.
                if key in conn_pins:
                    errors.append("composition pin %s-%s connected but absent from netlist" % (ref, num))
    extra_connections = conn_pins - connected_pins_in_comps
    if extra_connections:
        for key in sorted(extra_connections, key=str)[:20]:
            errors.append("connection to pin not declared by netlist: %r" % (key,))

    # Module ownership: every component belongs to exactly one module.
    owners = Counter()
    for m in cx.get("modules", []):
        if not isinstance(m, dict):
            continue
        for cid in (m.get("coreComponents") or []) + (m.get("peripheralComponents") or []):
            owners[cid] += 1
            if cid not in by_id:
                errors.append("connectivity module references unknown componentId %r" % cid)
    for cid in by_id:
        if owners[cid] != 1:
            errors.append("component %r belongs to %d modules (expected 1)" % (cid, owners[cid]))

    # Geometry placements: designators unique, pin coords/net names match.
    for mi, m in enumerate(comp.get("modules", [])):
        seen = set()
        for pi, p in enumerate(m.get("placements", [])):
            d = p.get("designator")
            if d in seen:
                errors.append("modules[%d] duplicate placement designator %r" % (mi, d))
            seen.add(d)
            c = by_ref.get(d, [None])[0] if d in by_ref else None
            if c is None:
                errors.append("modules[%d].placements[%d] unknown designator %r" % (mi, pi, d))
                continue
            cpins = {str(x.get("number")): x for x in c.get("pins", [])}
            for gp in p.get("pins", []):
                num = str(gp.get("number"))
                cp = cpins.get(num)
                if cp is None:
                    errors.append("placement %s pin %s absent from connectivity" % (d, num))
                    continue
                if any(k in cp and gp.get(k) != cp[k] for k in ("x", "y")):
                    errors.append("placement %s pin %s x/y differs from connectivity" % (d, num))
                if expected_by_ref.get(d, {}).get(num) != gp.get("net"):
                    errors.append("placement %s pin %s net %r differs from netlist %r" %
                                  (d, num, gp.get("net"), expected_by_ref.get(d, {}).get(num)))

    return errors, len(net_expected), len(comps), len(conns)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--composition", default=os.path.join(
        HERE, "plans", "B04-2A_CONV1", "composition.json"))
    ap.add_argument("--netlist", default=os.path.join(HERE, "split_netlists", "B04-2A.txt"))
    ap.add_argument("--schema", default=os.path.join(HERE, "inventory", "sch_compose_schema.json"))
    args = ap.parse_args()
    errors, pin_count, comp_count, conn_count = validate(
        args.composition, args.netlist, args.schema)
    print("composition:", os.path.abspath(args.composition))
    print("netlist    :", os.path.abspath(args.netlist))
    print("components :", comp_count, "netlist pins:", pin_count, "connections:", conn_count)
    if errors:
        print("FAIL: %d problem(s)" % len(errors))
        for e in errors[:100]:
            print("  -", e)
        if len(errors) > 100:
            print("  ... and %d more" % (len(errors) - 100))
        return 1
    print("PASS: schema structure, netlist pin/net mapping, uniqueness, ownership and geometry consistency")
    return 0


if __name__ == "__main__":
    sys.exit(main())
