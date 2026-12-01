import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
TARGET = "f57e0e4fad4f703c"

def main():
    cur_type = None
    in_target = False
    comp_ids = []
    pad_ids = []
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
            if not in_target:
                continue
            if h.get("type") == "COMPONENT" and len(comp_ids) < 5:
                comp_ids.append(h.get("id"))
            if h.get("type") == "PAD_NET" and len(pad_ids) < 5:
                pad_ids.append((h.get("id"), b))
    print("comp_ids", comp_ids)
    for i, b in pad_ids:
        print("pad", i, b)

if __name__ == "__main__":
    main()
