import json
import subprocess


def run(args):
    r = subprocess.run(args, capture_output=True)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return None


d = run(["easyeda", "health"])
wins = (d or {}).get("found", {}).get("raw", {}).get("windows", [])
print("windows", [(w.get("windowId"), (w.get("context") or {}).get("projectName")) for w in wins])
for w in wins:
    wid = w.get("windowId")
    if (w.get("context") or {}).get("projectName") != "74CNN-BRD":
        continue
    d = run(["easyeda", "board", "list", "--project", "74CNN-BRD", "--window", wid])
    print("list via", wid[:8], bool(d and d.get("ok")))
    if d and d.get("ok"):
        bs = d.get("result", {}).get("boards") or []
        print("boards", len(bs))
        for b in bs:
            n = b.get("name", "")
            if "B04-2" in n or "B10-2" in n:
                print("  ", n, b.get("schematicUuid"), b.get("pcbUuid"))
    break
