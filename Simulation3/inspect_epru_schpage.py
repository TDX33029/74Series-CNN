import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    found = 0
    in_doc = False
    doc = None
    nrec = 0
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    continue
                if d.get("docType") == "SCH_PAGE":
                    found += 1
                    print("\n=== SCH_PAGE", found, d.get("uuid"))
                    doc = d
                    in_doc = True
                    nrec = 0
                    continue
                in_doc = False
            if not in_doc or "||" not in line:
                continue
            if nrec >= 12:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
            except Exception:
                continue
            print(h.get("type"), body.strip()[:300])
            nrec += 1
            if found >= 2 and nrec >= 12:
                return

if __name__ == "__main__":
    main()
