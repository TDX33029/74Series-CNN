import json, math
b=json.load(open("tools/route_b01/work/B01_baseline_20261122.json"))
a=json.load(open("tools/route_b01/work/B01_FINAL.json"))

def comp_map(d):
    return {c["designator"]:(c["x"],c["y"],c["rotation"],c["layer"]) for c in d["components"]}
mb,ma=comp_map(b),comp_map(a)
fixed=[k for k in ma if k.startswith("J") or k.startswith("LED") or k.startswith("Q") or k.startswith("R") or k.startswith("RP")]
diff=[]
for k in fixed:
    if k not in mb: diff.append((k,"missing in baseline")); continue
    if mb[k]!=ma[k]: diff.append((k,mb[k],ma[k]))
print("fixed objects checked:",len(fixed))
print("fixed object changes:",len(diff))
for x in diff[:20]: print("   ",x)
print("all component changes:")
allc=[(k,mb[k],ma[k]) for k in ma if k in mb and mb[k]!=ma[k]]
print("  ",len(allc))
print("outline baseline:",b["outline"]["bbox"])
print("outline final   :",a["outline"]["bbox"])
print("outline equal:",b["outline"]["bbox"]==a["outline"]["bbox"])
print("copper layers final:",a["copperLayers"])
print("pours final:",len(a["copper"]["pours"]),"poured:",len(a["copper"]["poured"]),"fills:",len(a["copper"]["fills"]),"regions:",len(a["copper"]["regions"]))
print("tracks baseline:",len(b["copper"]["lines"]),"final:",len(a["copper"]["lines"]))
print("vias baseline:",len(b["copper"]["vias"]),"final:",len(a["copper"]["vias"]))
