import json, os, shutil, datetime

p = os.path.join(os.path.dirname(__file__), "..", ".work", "auth", "B04R_FINAL_VERIFY.json")
p = os.path.abspath(p)
shutil.copy2(p, p + ".bak_20261130_before_targeted")
d = json.load(open(p, encoding="utf-8"))
d["1"].update({
    "count": 82, "plan": 82, "back": 48,
    "drc": {"cats": [{"name": "Connection Error", "n": 433}], "detail": []},
})
d["1"].pop("resistor_relocation", None)
d["1"]["targeted_edit"] = {
    "date": "2026-11-30",
    "moved_to_board2": {
        "R126": [3200.0, 180.0], "R135": [3200.0, 312.0],
        "R140": [3200.0, 444.0], "R146": [3260.0, 444.0],
    },
    "deleted": ["R127", "R134", "R141"],
    "note": "4 个 1k 上拉随原理图/网表迁到 B2；3 个假负载/空件删除。J1 pin40 LEDPWR_A 保留为跨板标签。",
}
d["2"].update({
    "count": 151, "plan": 151, "back": 97,
    "drc": {"cats": [{"name": "Connection Error", "n": 624}], "detail": []},
})
d["2"]["targeted_edit"] = {
    "date": "2026-11-30",
    "added": {
        "R126": [3200.0, 180.0], "R135": [3200.0, 312.0],
        "R140": [3200.0, 444.0], "R146": [3260.0, 444.0],
    },
    "j1_fix": {"center": [107.5, 1614.173], "rotation": 90, "layer": 1,
               "note": "import-changes 会把 J1 移到板外并旋转归零，已修回"},
}
json.dump(d, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("updated", p)
