import json
from collections import defaultdict

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
TARGETS = {"B02_TIMING", "B03-1_MEMORY"}


def main():
    boards = {}
    cur_type = None
    cur_uuid = None
    pcb_board = None
    pcb_title = None
    comps = {}
    designators = {}
    padnets = defaultdict(dict)
    in_target = False

    def flush():
        nonlocal comps, designators, padnets, pcb_board, pcb_title, in_target
        if in_target:
            print("\n=== PCB", pcb_title, "board", pcb_board)
            # find header designators
            for cid, des in designators.items():
                if des.startswith("J"):
                    p = padnets.get(cid, {})
                    if len(p) >= 32:
                        print("HEADER", des, "pins", len(p))
                        for pin in sorted(p, key=lambda x: int(x) if x.isdigit() else 999):
                            print(f"  {pin}={p[pin]}")
        comps = {}
        designators = {}
        padnets = defaultdict(dict)
        in_target = False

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
                cur_uuid = d.get("uuid")
                continue
            if cur_type not in ("BOARD", "PCB") or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
                b = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            if h.get("type") == "META":
                if cur_type == "BOARD":
                    boards[cur_uuid] = b.get("title")
                elif cur_type == "PCB":
                    pcb_board = b.get("board")
                    pcb_title = b.get("title")
                    title = boards.get(pcb_board)
                    in_target = title in TARGETS
            elif in_target and h.get("type") == "COMPONENT":
                comps[h.get("id")] = b
            elif in_target and h.get("type") == "ATTR" and b.get("key") == "Designator":
                designators[b.get("parentId")] = b.get("value")
            elif in_target and h.get("type") == "PAD_NET":
                ident = h.get("id") or []
                if len(ident) >= 3:
                    padnets[ident[1]][str(ident[2])] = b.get("padNet")
    flush()


if __name__ == "__main__":
    main()
