"""Build 6-net autoroute batches for B11-2_BUSFAB from fresh baseline dump."""
import collections
import json
import re
from pathlib import Path

BASE = Path(r"D:\Document\tempPrj\74Series-CNN\tools\route_b01\route_b11")
d = json.load(open(BASE / "B11-2_BUSFAB_before.json", encoding="utf-8"))
bynet = collections.defaultdict(list)
for c in d["components"]:
    for pad in c.get("pads", []):
        if pad.get("net"):
            bynet[pad["net"]].append(c["designator"])

SIG = [n for n, v in bynet.items() if len(v) >= 2 and n not in ("GND", "+5V", "+VLED")]
named = [n for n in SIG if not n.startswith("$")]
auto = [n for n in SIG if n.startswith("$")]
named.sort(key=lambda n: (-len(bynet[n]), n))


def akey(n):
    m = re.match(r"\$(\d+)N(\d+)", n)
    if not m:
        return (99, 0)
    return (int(m.group(1)), int(m.group(2)))


auto.sort(key=akey)
order = named + auto
batches = [order[i:i + 6] for i in range(0, len(order), 6)]
json.dump(batches, open(BASE / "_batches.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("total nets:", len(order), "named:", len(named), "auto:", len(auto),
      "batches:", len(batches))
for i, b in enumerate(batches):
    print(i, b)
