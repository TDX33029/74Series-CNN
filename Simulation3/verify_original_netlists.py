import json
import os
import re
import sys
from collections import defaultdict

EPRU = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"
OLD = r"D:\Document\tempPrj\74Series-CNN\Simulation\final_sim_20261121\eda_export\boards"
WANTED = ["B01_SUPERVISOR", "B02_TIMING"] + [f"B03-{i}_MEMORY" for i in range(1, 9)] + [
    "B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO", "B13_LUT_REF"
]


def parse_epru():
    boards = {}          # board uuid -> title
    schs = {}            # sch uuid -> (title, board uuid)
    pages = defaultdict(list)  # sch uuid -> list of designators
    cur = None
    cur_uuid = None
    page_sch = None
    page_des = []
    meta_seen = False

    def flush_page():
        nonlocal page_sch, page_des
        if page_sch:
            pages[page_sch].extend(page_des)
        page_sch = None
        page_des = []

    with open(EPRU, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"type":"DOCHEAD"' in line and "||" in line:
                flush_page()
                head, body = line.split("||", 1)
                try:
                    d = json.loads(body.strip().rstrip("|"))
                except Exception:
                    cur = None
                    continue
                cur = d.get("docType")
                cur_uuid = d.get("uuid")
                meta_seen = False
                continue
            if cur not in ("BOARD", "SCH", "SCH_PAGE") or "||" not in line:
                continue
            head, body = line.split("||", 1)
            try:
                h = json.loads(head.strip())
                b = json.loads(body.strip().rstrip("|"))
            except Exception:
                continue
            if h.get("type") == "META":
                if cur == "BOARD" and not meta_seen:
                    boards[cur_uuid] = b.get("title")
                    meta_seen = True
                elif cur == "SCH" and not meta_seen:
                    schs[cur_uuid] = (b.get("title"), b.get("board"))
                    meta_seen = True
                elif cur == "SCH_PAGE":
                    page_sch = b.get("schematic")
            elif cur == "SCH_PAGE" and h.get("type") == "ATTR" and b.get("key") == "Designator":
                v = b.get("value")
                if v:
                    page_des.append(str(v))
    flush_page()
    return boards, schs, pages


def net_designators(path):
    text = open(path, encoding="utf-8", errors="replace").read().splitlines()
    out = []
    for i, line in enumerate(text):
        if line.strip() == "DESIGNATOR" and i + 1 < len(text):
            out.append(text[i + 1].strip())
    return out


def main():
    boards, schs, pages = parse_epru()
    board_to_sch = {}
    for su, (title, bu) in schs.items():
        board_to_sch[bu] = su
    # title -> board uuid
    title_to_board = {t: u for u, t in boards.items() if t}
    print("epru boards", len(boards), "schs", len(schs), "pages", sum(len(v) for v in pages.values()))
    results = []
    for name in WANTED:
        bu = title_to_board.get(name)
        if not bu:
            results.append((name, "NO_BOARD", 0, 0, "", ""))
            continue
        su = board_to_sch.get(bu)
        if not su:
            results.append((name, "NO_SCH", 0, 0, "", ""))
            continue
        epru_set = set(pages.get(su, []))
        old_path = os.path.join(OLD, name + ".txt")
        if not os.path.exists(old_path):
            results.append((name, "NO_FILE", len(epru_set), 0, "", ""))
            continue
        old_list = net_designators(old_path)
        old_set = set(old_list)
        missing = sorted(epru_set - old_set)
        extra = sorted(old_set - epru_set)
        results.append((name, "OK" if not missing and not extra else "DIFF", len(epru_set), len(old_set), ",".join(missing[:12]), ",".join(extra[:12])))
    print("name,status,epru_des,old_des,missing,extra")
    for r in results:
        print(",".join(map(str, r)))


if __name__ == "__main__":
    main()
