import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    n = 0
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' not in line or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                d = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            if d.get("docType") not in ("BOARD", "SCH", "PCB"):
                continue
            print(json.dumps(d, ensure_ascii=False))
            n += 1
            if n >= 12:
                break

if __name__ == "__main__":
    main()
