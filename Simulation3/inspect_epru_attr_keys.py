import json
from collections import Counter

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    keys = Counter()
    vals = {}
    in_page = False
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    continue
                if d.get("docType") == "SCH_PAGE":
                    in_page = True
                    continue
                in_page = False
            if not in_page or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
                b = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            if h.get("type") == "ATTR":
                k = b.get("key")
                keys[k] += 1
                vals.setdefault(k, []).append(b.get("value"))
            if h.get("type") == "COMPONENT":
                pass
    print(keys)
    for k, v in vals.items():
        print(k, v[:10])

if __name__ == "__main__":
    main()
