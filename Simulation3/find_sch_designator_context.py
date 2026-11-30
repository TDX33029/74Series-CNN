P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_page = False
    buf = []
    page = None
    with open(P, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                head, body = line.split("||", 1)
                if '"docType":"SCH_PAGE"' in body:
                    page = body[:80]
                    in_page = True
                    buf = []
                else:
                    in_page = False
                continue
            if not in_page:
                continue
            buf.append(line.rstrip("\n"))
            if len(buf) > 12:
                buf.pop(0)
            if '"key":"Designator"' in line:
                print("=== PAGE", page)
                for l in buf:
                    print(l[:1200])
                return

if __name__ == "__main__":
    main()
