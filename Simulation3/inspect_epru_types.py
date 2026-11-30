import json
from collections import Counter

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    types = Counter()
    docs = Counter()
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
            except Exception:
                continue
            t = h.get("type")
            types[t] += 1
            if t == "DOCHEAD":
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    continue
                docs[d.get("docType")] += 1
    print("record types", types.most_common(40))
    print("doc types", docs)

if __name__ == "__main__":
    main()
