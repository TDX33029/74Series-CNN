import json
import sys

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    n = 0
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' not in line or "||" not in line:
                continue
            head, body = line.split("||", 1)
            body = body.strip()
            if body.endswith("|"):
                body = body[:-1]
            try:
                d = json.loads(body)
            except Exception as e:
                print("parse error", e, body[:80])
                continue
            print(d.get("docType"), d.get("uuid"), d.get("title"), sorted(d.keys()))
            n += 1
            if n >= 20:
                break

if __name__ == "__main__":
    main()
