import json

P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    in_page = False
    comps = []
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
                comps.append(b)
            elif h.get("type") == "ATTR" and b.get("key") == "Designator":
                attrs.append(b)
    print("components", len(comps), "designators", len(attrs))
    for c, a in list(zip(comps, attrs))[:10]:
        print("COMP partId", c.get("partId"), "attrs", c.get("attrs"), "=>", a.get("value"), "parentId", a.get("parentId"))
    print("first 10 partIds", [c.get("partId") for c in comps[:10]])
    print("first 10 attr parentIds", [a.get("parentId") for a in attrs[:10]])

if __name__ == "__main__":
    main()
