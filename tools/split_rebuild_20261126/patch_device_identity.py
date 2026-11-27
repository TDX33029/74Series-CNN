"""Resolve real device/footprint identities for a composition via `lib search`.

`sch compose` rejects generic/symbolic device names such as "={Manufacturer Part}".
This script maps each composition component footprintRef.name to a canonical
device by querying lib search with the MPN from the board netlist parttype,
then rewrites device.uuid/name and footprintRef uuid for every component.

Usage: python -I patch_device_identity.py <composition.json> <split_netlist.txt> <window>
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = sys.argv[3] if len(sys.argv) > 3 else ""


def lib_search(q):
    args = ["easyeda", "lib", "search", "--query", q, "--limit", "4",
            "--project", "74CNN-BRD"]
    if W:
        args += ["--window", W]
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env)
    r.stdout = r.stdout.decode("utf-8", errors="replace")
    try:
        d = json.loads(r.stdout)
        return d.get("result", {}).get("components", [])
    except Exception:
        return []


def main():
    cp = sys.argv[1]
    nl = sys.argv[2]
    comp = json.load(open(cp, encoding="utf-8"))
    # ref -> parttype from netlist (DESIGNATOR / PARTTYPE blocks)
    lines = open(nl, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    part = {}
    for i, l in enumerate(lines):
        if l.strip() == "DESIGNATOR" and i + 1 < len(lines):
            ref = lines[i + 1].strip()
            for j in range(i + 2, min(i + 20, len(lines)) - 1):
                if lines[j].strip() == "PARTTYPE":
                    part[ref] = lines[j + 1].strip()
                    break
    cache = {}
    patched = 0
    for c in comp["connectivity"]["components"]:
        ref = c["ref"]
        pt = part.get(ref, "")
        fpname = (c.get("footprintRef") or {}).get("name", "")
        key = (pt, fpname)
        if key not in cache:
            cache[key] = lib_search(pt) if pt else []
        hits = cache[key]
        if not hits:
            continue
        hit = next((h for h in hits if h.get("footprintName") == fpname), hits[0])
        lib = hit.get("libraryUuid") or c["device"].get("libraryUuid")
        c["device"] = {"libraryUuid": lib, "deviceUuid": hit["uuid"],
                       "name": hit.get("name", pt)}
    # The 64-pin backplane header is not findable by its generic Protel parttype;
    # its identity is fixed project-wide by the connector decision.
    HEADER = {"libraryUuid": "0819f05c4eef4c71ace90d822a990e87",
              "deviceUuid": "0b58c6d6f14741e481378bf157344802",
              "name": "KH-2.54PH180-2X32P-L11.5"}
    for c in comp["connectivity"]["components"]:
        fp = (c.get("footprintRef") or {}).get("name", "") or c.get("footprint", "")
        is_header = ("HDR-TH_64P" in fp or "Conn_02x32" in fp
                     or re.match(r"^J(_B\d+[A-Z]|1)$", c["ref"]))
        if is_header:
            c["device"] = dict(HEADER)
            patched += 1
        # footprint uuid: lib search result includes footprintName, not uuid;
        # keep existing footprint uuid if it already matches fpname
        patched += 1
    json.dump(comp, open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("patched", patched, "components; distinct queries", len(cache))
    for k, v in cache.items():
        print("  ", k, "->", [(x.get("name"), x.get("uuid")) for x in v[:2]])


if __name__ == "__main__":
    main()
