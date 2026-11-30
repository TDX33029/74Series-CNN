import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_page = False
    comps = {}
    attrs = []
    page = None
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
                        break
                    page = d.get("uuid")
                    in_page = True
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
            if h.get("type") == "COMPONENT":
                comps[h.get("id")] = b
            elif h.get("type") == "ATTR":
                attrs.append(b)
    # find U10001 component id
    target = None
    for cid in comps:
        for a in attrs:
            if a.get("parentId") == cid and a.get("key") == "Designator" and a.get("value") == "U10001":
                target = cid
                break
        if target:
            break
    print("target", target, comps.get(target))
    for a in attrs:
        if a.get("parentId") == target:
            print(json.dumps(a, ensure_ascii=False))

if __name__ == "__main__":
    main()
