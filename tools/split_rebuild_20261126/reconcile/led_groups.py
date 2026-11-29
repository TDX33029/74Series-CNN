import json
import os
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
DATA = os.path.join(os.path.dirname(ROOT), "b04_batch", "data")


def norm(n):
    if not n:
        return ""
    return n.split("::")[-1].lstrip("$")


def main():
    # 原始 6 板：功能名 -> (网络集合, 组号 0电源/1控制/2数据)
    func = {}
    for f in sorted(glob.glob(os.path.join(DATA, "B04-*_board.json"))):
        d = json.load(open(f, encoding="utf-8"))
        board = os.path.basename(f).replace("_board.json", "")
        leds = sorted([c for c in d["comps"] if c["des"].startswith("LED")],
                      key=lambda z: (z["bbox"]["minY"] + z["bbox"]["maxY"]) / 2.0)
        ys = [(c["bbox"]["minY"] + c["bbox"]["maxY"]) / 2.0 for c in leds]
        gaps = [i for i in range(len(ys) - 1) if abs(ys[i + 1] - ys[i]) > 150]
        assert len(gaps) == 2, (board, gaps)
        for i, c in enumerate(leds):
            nets = tuple(sorted(norm(p.get("net")) for p in c.get("pins", [])))
            g = 0 if i <= gaps[0] else (1 if i <= gaps[1] else 2)
            func[(board, nets)] = (c["des"], g)

    # B04_model: old_ref -> (board, nets)
    m = json.load(open(os.path.join(AUTH, "B04_model.json"), encoding="utf-8"))
    refnet = {}
    for dev, pins in zip(m["devices"], m["dev_pins"]):
        if dev.get("kind") == "LED":
            nets = tuple(sorted(norm(v) for v in pins.values()))
            refnet[(dev["board"], dev["ref"])] = nets

    b = json.load(open(os.path.join(AUTH, "B04R_build.json"), encoding="utf-8"))["boards"]
    counts = []
    for bi, bd in enumerate(b, 1):
        leds = [x for x in bd["front"] if x["kind"] == "LED"]
        cnt = [0, 0, 0]
        unmapped = []
        detail = []
        for l in leds:
            key = (l["board"], l["old_ref"])
            nets = refnet.get(key)
            f = func.get((l["board"], nets))
            if not f:
                # 少数电源 LED 没有串阻，网络只有 GND，用 old_ref 的功能名兜底
                for (bd, _n), (fn, g) in func.items():
                    if bd == l["board"] and fn == l["old_ref"]:
                        f = (fn, g)
                        break
            if not f:
                unmapped.append((l["ref"], key, nets))
                continue
            cnt[f[1]] += 1
            detail.append((f[1], f[0], l["ref"]))
        counts.append((bi, len(leds), cnt, unmapped))
        print("board%d LEDs=%d groups=%s unmapped=%s" % (bi, len(leds), cnt, unmapped[:2]))
        print("   ", sorted(detail)[:4], "...", sorted(detail)[-3:])
    assert all(not u for _, _, _, u in counts)


if __name__ == "__main__":
    main()
