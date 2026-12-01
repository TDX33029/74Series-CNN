import json
from collections import defaultdict

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
TARGET_BOARDS = {"e795e893bb09556f", "f57e0e4fad4f703c"}  # B02, B03-1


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


def main():
    cur_type = None
    pcb_board = None
    pcb_title = None
    comps = {}
    designators = {}
    padnets = defaultdict(dict)
    in_target = False
    counts = defaultdict(int)

    def flush():
        nonlocal comps, designators, padnets, in_target, counts
        if in_target:
            print("\n=== PCB", pcb_title, "board", pcb_board, "counts", dict(counts))
            for cid, des in designators.items():
                if des.startswith("J"):
                    p = padnets.get(cid, {})
                    print("J", des, "pins", len(p), "cid", cid)
                    if len(p) >= 32:
                        for pin in sorted(p, key=lambda x: int(x) if x.isdigit() else 999):
                            print(f"  {pin}={p[pin]}")
        comps = {}
        designators = {}
        padnets = defaultdict(dict)
        in_target = False
        counts = defaultdict(int)

    with open(P, encoding="utf-8", errors="replace") as f:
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
                pcb_board = b.get("board")
                pcb_title = b.get("title")
                in_target = pcb_board in TARGET_BOARDS
            if not in_target:
                continue
            counts[t] += 1
            if t == "COMPONENT":
                comps[h.get("id")] = b
            elif t == "ATTR" and b.get("key") == "Designator":
                designators[b.get("parentId")] = b.get("value")
            elif t == "PAD_NET":
                ident = parse_id(h.get("id"))
                if ident and len(ident) >= 3:
                    padnets[ident[1]][str(ident[2])] = b.get("padNet")
    flush()


if __name__ == "__main__":
    main()
