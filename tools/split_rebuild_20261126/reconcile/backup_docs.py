#!/usr/bin/env python3
"""备份指定板子的全部文档（原理图每页 + PCB）到 .work/auth/backup/。

安全网：在新建 9 块板、以及最终删除旧 B04-1~6 之前，先把旧文档源码落盘。
一旦新板建错、或误删旧板，可用 setDocumentSource / importProjectByProjectFile 还原。

用法：
  python -I reconcile/backup_docs.py --prefix B04-
  python -I reconcile/backup_docs.py --names B04-1_CONV1,B04-2_CONV1
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".work", "auth", "backup")


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def boards():
    return br.ex("return await eda.dmt_Board.getAllBoardsInfo();") or []


def open_doc(uuid):
    br.ex("""
    await eda.dmt_EditorControl.openDocument(%s);
    await eda.dmt_EditorControl.waitForDocumentReady(%s);
    return true;
    """ % (json.dumps(uuid), json.dumps(uuid)), timeout=120)


def doc_source(uuid):
    open_doc(uuid)
    return br.ex("return await eda.sys_FileManager.getDocumentSource();", timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default=None)
    ap.add_argument("--names", default=None)
    a = ap.parse_args()

    bs = boards()
    if a.names:
        want = {n.strip() for n in a.names.split(",") if n.strip()}
        sel = [b for b in bs if b["name"] in want]
    elif a.prefix:
        sel = [b for b in bs if b["name"].startswith(a.prefix)]
    else:
        sel = bs
    sel.sort(key=lambda b: b["name"])

    os.makedirs(OUT, exist_ok=True)
    log("=" * 84)
    log("备份文档  %d 块板 -> %s" % (len(sel), OUT))
    log("=" * 84)

    manifest = []
    nfail = 0
    for b in sel:
        name = b["name"]
        rec = {"board": name, "boardUuid": b["uuid"], "docs": []}
        sch = b.get("schematic") or {}
        pcb = b.get("pcb") or {}
        pages = sch.get("page") or []
        log("")
        log("  %s  页 %d" % (name, len(pages)))
        for pi, pg in enumerate(pages):
            try:
                src = doc_source(pg["uuid"])
            except Exception as e:
                src = None
                log("     页%d 读取异常 %s" % (pi + 1, str(e)[:80]))
            if not src:
                # 有些页是空页，源码可能为空字符串
                src = src or ""
            fn = "%s__%s__p%d.txt" % (name, pg.get("name", "page"), pi + 1)
            fn = fn.replace("/", "_").replace("\\", "_").replace(":", "_")
            with open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="\n") as f:
                f.write(src)
            rec["docs"].append({"kind": "schematic", "uuid": pg["uuid"],
                                "name": pg.get("name"), "file": fn,
                                "bytes": len(src)})
            log("     页%-2d %-16s %6d 字节 -> %s"
                % (pi + 1, pg.get("name"), len(src), fn))
            if not src:
                nfail += 1
        if pcb.get("uuid"):
            try:
                src = doc_source(pcb["uuid"])
            except Exception as e:
                src = None
                log("     PCB 读取异常 %s" % str(e)[:80])
            src = src or ""
            fn = ("%s__PCB__%s.txt" % (name, pcb.get("name", "pcb"))
                  ).replace("/", "_").replace("\\", "_").replace(":", "_")
            with open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="\n") as f:
                f.write(src)
            rec["docs"].append({"kind": "pcb", "uuid": pcb["uuid"],
                                "name": pcb.get("name"), "file": fn,
                                "bytes": len(src)})
            log("     PCB  %-16s %6d 字节 -> %s"
                % (pcb.get("name"), len(src), fn))
            if not src:
                nfail += 1
        manifest.append(rec)

    mp = os.path.join(OUT, "manifest.json")
    json.dump(manifest, open(mp, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("")
    log("  空文档 %d 个（空页/空 PCB 正常）" % nfail)
    log("  -> %s" % mp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
