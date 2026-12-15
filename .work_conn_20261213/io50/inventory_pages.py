import zipfile, json, collections, os, sys

def parse_docs(path):
    z = zipfile.ZipFile(path)
    raw = z.read("74CNN-BRD-CONN.epru").decode("utf-8", errors="replace")
    docs = {}
    cur = None
    for rec in raw.split("\n"):
        if not rec.strip(): continue
        if '"DOCHEAD"' in rec:
            try:
                d, _ = json.JSONDecoder().raw_decode(rec[rec.find('{'):])
            except Exception:
                continue
            cur = d.get("docType") or d.get("type")
            uuid = None
            for k in ("uuid", "id", "docUuid"):
                if d.get(k): uuid = d[k]; break
            title = d.get("title") or d.get("name") or ""
            if cur and uuid:
                docs.setdefault(cur, []).append((uuid, title))
            continue
    return docs

for path in sys.argv[1:]:
    print("==", path)
    try:
        docs = parse_docs(path)
    except Exception as e:
        print(" ERR", e); continue
    for k, v in docs.items():
        print(f" {k}: {len(v)}")
        for u, t in v: print("   ", u, t)
