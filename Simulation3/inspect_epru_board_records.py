import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_doc = False
    nrec = 0
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    continue
                if d.get("docType") == "BOARD":
                    print("\n=== BOARD", d.get("uuid"))
                    in_doc = True
                    nrec = 0
                    continue
                in_doc = False
            if not in_doc or "||" not in line:
                continue
            if nrec >= 20:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
            except Exception:
                continue
            print(h.get("type"), body.strip()[:400])
            nrec += 1

if __name__ == "__main__":
    main()
