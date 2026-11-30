import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_page = False
    n = 0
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
                    n = 0
                    print("=== PAGE", d.get("uuid"))
                else:
                    in_page = False
                continue
            if not in_page or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
                b = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            print(n, h.get("type"), json.dumps(b, ensure_ascii=False)[:1200])
            n += 1
            if n >= 30:
                return

if __name__ == "__main__":
    main()
