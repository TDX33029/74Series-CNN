import json
from collections import Counter

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_page = False
    page = None
    counts = Counter()
    samples = {}
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    continue
                if d.get("docType") == "SCH_PAGE":
                    if page is not None:
                        print("PAGE", page, dict(counts))
                        for k, v in samples.items():
                            print("SAMPLE", k, v[:600])
                        return
                    page = d.get("uuid")
                    in_page = True
                    counts = Counter()
                    samples = {}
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
            t = h.get("type")
            counts[t] += 1
            samples.setdefault(t, body.strip())

if __name__ == "__main__":
    main()
