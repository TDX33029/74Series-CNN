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
                comps[b.get("partId")] = b
            elif h.get("type") == "ATTR":
                attrs.append(b)
    # find component whose Designator is U10001
    target = None
    for pid, c in comps.items():
        ca = [a for a in attrs if a.get("parentId") == pid and a.get("key") == "Designator"]
        if ca and ca[0].get("value") == "U10001":
            target = pid
            break
    print("target", target, "component", json.dumps(comps.get(target), ensure_ascii=False))
    for a in attrs:
        if a.get("parentId") == target:
            print(json.dumps(a, ensure_ascii=False))

if __name__ == "__main__":
    main()
