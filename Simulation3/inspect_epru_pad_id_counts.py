import json
from collections import Counter

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
TARGET = "f57e0e4fad4f703c"

def main():
    cur_type = None
    in_target = False
    ids = Counter()
    total = 0
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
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
            if h.get("type") == "META":
                in_target = b.get("board") == TARGET
            if in_target and h.get("type") == "PAD_NET":
                total += 1
                ident = h.get("id") or []
                ids[ident[1] if len(ident) > 1 else None] += 1
    print("total", total, "unique", len(ids))
    print(ids.most_common(10))

if __name__ == "__main__":
    main()
