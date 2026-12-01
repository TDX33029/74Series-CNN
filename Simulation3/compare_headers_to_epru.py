"""Compare fresh Protel2 header pin maps with the original .epru PCB PAD_NET truth.

The .epru PCB stores PAD_NET per component/pad, which is the physical board net
assignment. We compare every J* header with >=32 pads against the fresh netlist.
"""
import json
import os
import re
from collections import defaultdict

EPRU = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
NEW = r"D:\Document\tempPrj\74Series-CNN\Simulation3\original_74CNN-BRD"

BOARDS = {
    "B01_SUPERVISOR": "ccf72533a8c864d6",
    "B02_TIMING": "e795e893bb09556f",
    "B03-1_MEMORY": "f57e0e4fad4f703c",
    "B03-2_MEMORY": "bc3fad9b7e8ec5a2",
    "B03-3_MEMORY": "f725587d6475c2ac",
    "B03-4_MEMORY": "2b188c4856e38cdc",
    "B03-5_MEMORY": "7a885e7368d9bf4e",
    "B03-6_MEMORY": "7ce08918bdd2f203",
    "B03-7_MEMORY": "5e17e93c17d2eb8f",
    "B03-8_MEMORY": "8e412e2988c06861",
    "B11-1_BUSFAB": "08344bb6aa7a2e66",
    "B11-2_BUSFAB": "53ff6c15cef6134f",
    "B12-1_HOSTIO": "cc303fe62986f04e",
    "B12-2_HOSTIO": "bee8f776a9dd67ad",
    "B12-3_HOSTIO": "0c430ce2f4c986da",
    "B13_LUT_REF": "7e79ffedf831a4b2",
}
REV = {v: k for k, v in BOARDS.items()}


def parse_id(raw):
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            v = json.loads(raw)
            return v if isinstance(v, list) else None
        except Exception:
            return None
    return None


def read_epru_headers():
    cur_type = None
    board = None
    title = None
    designators = {}
    padnets = defaultdict(dict)
    headers = {}
    in_target = False

    def flush():
        nonlocal designators, padnets, in_target, headers
        if in_target:
            for cid, des in designators.items():
                if des.startswith("J"):
                    p = padnets.get(cid, {})
                    if len(p) >= 32:
                        headers[(title, des)] = dict(p)
        designators = {}
        padnets = defaultdict(dict)
        in_target = False

    with open(EPRU, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                flush()
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    cur_type = None
                    continue
                cur_type = d.get("docType")
                continue
            if cur_type != "PCB" or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
                b = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            t = h.get("type")
            if t == "META":
                board = b.get("board")
                title = REV.get(board)
                in_target = title is not None
            if not in_target:
                continue
            if t == "ATTR" and b.get("key") == "Designator":
                designators[b.get("parentId")] = b.get("value")
            elif t == "PAD_NET":
                ident = parse_id(h.get("id"))
                if ident and len(ident) >= 3:
                    padnets[ident[1]][str(ident[2])] = b.get("padNet")
    flush()
    return headers


def parse_net_headers(path):
    text = open(path, encoding="utf-8", errors="replace").read().splitlines()
    pins = defaultdict(dict)
    i = 0
    while i < len(text):
        if text[i].strip() == "(":
            i += 1
            name = text[i].strip() if i < len(text) else ""
            i += 1
            while i < len(text) and text[i].strip() != ")":
                m = re.match(r"^(.+?)-([0-9A-Za-z_]+)\s+", text[i].strip())
                if m and m.group(1).startswith("J"):
                    pins[m.group(1)][m.group(2)] = name
                i += 1
        i += 1
    return {d: p for d, p in pins.items() if len(p) >= 32}


def main():
    epru_headers = read_epru_headers()
    bad = 0
    for board in BOARDS:
        path = os.path.join(NEW, board + ".net")
        if not os.path.exists(path):
            print(board, "NO_FILE")
            bad += 1
            continue
        net_headers = parse_net_headers(path)
        for des, netpins in net_headers.items():
            pcbpins = epru_headers.get((board, des))
            if not pcbpins:
                print(board, des, "NO_EPRU_HEADER")
                bad += 1
                continue
            keys = set(netpins) | set(pcbpins)
            diffs = [(k, netpins.get(k), pcbpins.get(k)) for k in keys if netpins.get(k) != pcbpins.get(k)]
            print(f"{board:18} {des:8} pins={len(keys):2} diff={len(diffs):2}")
            for k, a, b in diffs[:8]:
                print(f"   pin {k}: net={a} epru={b}")
            bad += len(diffs)
    print("TOTAL DIFFS", bad)


if __name__ == "__main__":
    main()
