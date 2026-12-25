#!/usr/bin/env python3
"""W27C512 烧录 .bin/.hex 提交状态与内容总校验（只读，可重复执行）。

回答两个问题：
  1. 12 个烧录镜像的 `.bin` / `.hex` 是否都已提交进 git（tracked + in HEAD +
     工作区与 HEAD 逐字节一致 + 未被忽略）？
  2. 镜像字节、清单、文档、网表映射、生成器重放、仿真结论是否全部正确？

检查项：
  A 12 个镜像的 .bin/.hex 存在、大小正确、MD5 与硬编码期望值一致（不靠清单自证）
  B 24 个镜像文件全部 tracked / in HEAD / clean / 未被 .gitignore 忽略 / HEAD 字节 == 工作区
  C 仓库所有已跟踪 .bin 与 HEAD 逐字节一致；不存在未跟踪且未被忽略的 .bin/.hex
  D BOM/W27C512_BURN_MANIFEST.csv 与「网表 + BOM 重算」的 54 行逐字段一致
  E docs/W27C512_BURN_LIST.md 的 12 镜像表 + 54 片位号表与清单一致
  F 54 片 = 系统 52 + B13 参考 2；清单无重复、无缺失
  G 回跑 tools/verify_w27c512_burn.py：必须 CHECKS: 197  FAIL: 0 / RESULT: PASS

用法：
  python tools/verify_burn_bins.py             # 全部检查（含 197 项深度校验）
  python tools/verify_burn_bins.py --no-full   # 跳过 G（只查提交状态+镜像/清单/文档）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import verify_w27c512_burn as V  # noqa: E402

# 硬编码期望值：来源 = 2026-12-25 已提交的烧录镜像（与 docs 清单一致）。
# 任何镜像被改动都会在这里失败，不能靠重新生成清单把错误洗白。
EXPECTED = {
    "supervisor_lo": ("103f47c89d1de8932c1ae7c36e8eab91",
                      "d46964b495f11511e31f27bae9500564", 65536),
    "supervisor_hi": ("cd89c27b913bd74ca1e8f1ce8d84b943",
                      "c8f94df3fad375b0d128450b3afb3398", 65536),
    "timing":        ("e2d744f9f35222a655e124375fe5a71e",
                      "ae4dd0a28db94fe2eb923465b1f90f1c", 65536),
    "lut_lo":        ("89996c5a56bd9e3fa6b2e28ccf209357",
                      "5a1791ce2a1d2f2fef530b38fc9d870e", 65536),
    "lut_hi":        ("33765c78faf6370aae6cc3a780db35d3",
                      "d942fd1b8a0a3adebbe2f7d10554011d", 65536),
    "c1_rom1":       ("0955eca288bc6cf1fcd4d2a58d165d43",
                      "c85d5e52aab98617a953d3721c5fbd10", 65536),
    "c1_rom2":       ("0abca153364df304ebad36d8e4443905",
                      "942389d028060556909956570343777c", 65536),
    "c2_rom1":       ("0955eca288bc6cf1fcd4d2a58d165d43",
                      "c85d5e52aab98617a953d3721c5fbd10", 65536),
    "c2_rom2":       ("0abca153364df304ebad36d8e4443905",
                      "942389d028060556909956570343777c", 65536),
    "fc_rom1":       ("668e8f5080a1288cc04ad26b1f8425d5",
                      "d5e01034c35a6f175935682cf0e9ff1c", 65536),
    "fc_rom2":       ("0abca153364df304ebad36d8e4443905",
                      "942389d028060556909956570343777c", 65536),
    "bus_map":       ("d5f5cc7ec4350c7ef314e75687b19d6d",
                      "5644de25142f6c5d06ccd29f96d6c5e9", 65536),
}

MANIFEST_COLS = ["board", "ref", "scope", "role", "image", "data_bus",
                 "bom_part", "image_bin", "image_hex", "md5_bin", "md5_hex",
                 "sha256_bin", "size", "note"]
HEX_SIZE = 196608


class Checks:
    def __init__(self):
        self.n = 0
        self.fails = []

    def ok(self, cond, name, detail=""):
        self.n += 1
        if cond:
            print(f"ok   {name}" + (f" -- {detail}" if detail else ""))
        else:
            self.fails.append((name, detail))
            print(f"FAIL {name}" + (f" -- {detail}" if detail else ""))
        return bool(cond)


def read(p: str) -> bytes:
    with open(p, "rb") as f:
        return f.read()


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def rel(p: str) -> str:
    return os.path.relpath(p, ROOT).replace("\\", "/")


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout


def check_pinned_images(ch: Checks):
    print("\n[A] 12 image pairs: size + pinned MD5 + bin==hex")
    ch.ok(set(EXPECTED) == set(V.IMAGES), "EXPECTED covers all 12 IMAGES",
          f"missing={sorted(set(V.IMAGES) - set(EXPECTED))} "
          f"extra={sorted(set(EXPECTED) - set(V.IMAGES))}")
    for key, (bp, hp) in V.IMAGES.items():
        fb, fh = os.path.join(ROOT, bp), os.path.join(ROOT, hp)
        if not (os.path.exists(fb) and os.path.exists(fh)):
            ch.ok(False, f"exist {key}", f"{bp} / {hp}")
            continue
        b, h = read(fb), read(fh)
        mb, mh, sz = EXPECTED[key]
        ch.ok(len(b) == sz == 65536, f"size bin {key}", f"{len(b)}")
        ch.ok(len(h) == HEX_SIZE, f"size hex {key}", f"{len(h)}")
        ch.ok(md5(b) == mb, f"pinned md5 bin {key}", f"{md5(b)}")
        ch.ok(md5(h) == mh, f"pinned md5 hex {key}", f"{md5(h)}")
        ch.ok(bytes(int(t, 16) for t in h.split()) == b,
              f"bin==hex {key}", f"md5={mb[:12]}")
        ch.ok("_unsigned" not in bp and "_unsigned" not in hp,
              f"canonical path (not *_unsigned) {key}")


def check_git_state(ch: Checks):
    print("\n[B] 24 image files: tracked + in HEAD + clean + not ignored")
    for key, (bp, hp) in V.IMAGES.items():
        for p in (bp, hp):
            fp = os.path.join(ROOT, p)
            tracked = git("ls-files", "--error-unmatch", "--", p)[0] == 0
            in_head = git("cat-file", "-e", f"HEAD:{p}")[0] == 0
            ignored = git("check-ignore", "-q", "--", p)[0] == 0
            rc_show, blob = git("show", f"HEAD:{p}")
            same = rc_show == 0 and os.path.exists(fp) and blob == read(fp)
            clean = git("diff", "--quiet", "HEAD", "--", p)[0] == 0
            ch.ok(tracked and in_head and not ignored and same and clean,
                  f"committed+clean {p}",
                  f"tracked={tracked} inHEAD={in_head} ignored={ignored} "
                  f"head==work={same} clean={clean}")

    print("\n[C] all tracked .bin == HEAD; no untracked non-ignored .bin/.hex")
    rc, out = git("ls-files", "-z", "--", "*.bin")
    tracked_bins = [x.decode("utf-8") for x in out.split(b"\0") if x]
    bad = []
    for p in tracked_bins:
        rc_show, blob = git("show", f"HEAD:{p}")
        if rc_show != 0 or not os.path.exists(os.path.join(ROOT, p)) \
                or blob != read(os.path.join(ROOT, p)):
            bad.append(p)
    ch.ok(len(tracked_bins) >= 12, "tracked .bin present", f"n={len(tracked_bins)}")
    ch.ok(not bad, f"all {len(tracked_bins)} tracked .bin == HEAD",
          f"diff={bad[:5]}")

    rc, out = git("ls-files", "--others", "--exclude-standard", "-z",
                  "--", "*.bin", "*.hex")
    untracked = [x.decode("utf-8") for x in out.split(b"\0") if x]
    ch.ok(not untracked, "no untracked non-ignored .bin/.hex",
          f"n={len(untracked)} {untracked[:5]}")

    # netlist/BOM-driven manifest & docs
    rc, out = git("ls-files", "--error-unmatch", "--", "BOM/W27C512_BURN_MANIFEST.csv")
    ch.ok(rc == 0, "BOM/W27C512_BURN_MANIFEST.csv tracked")
    rc, out = git("ls-files", "--error-unmatch", "--", "docs/W27C512_BURN_LIST.md")
    ch.ok(rc == 0, "docs/W27C512_BURN_LIST.md tracked")
    rc, out = git("ls-files", "--error-unmatch", "--", "tools/verify_w27c512_burn.py")
    ch.ok(rc == 0, "tools/verify_w27c512_burn.py tracked")
    return tracked_bins


def load_bom():
    rows = list(csv.DictReader(open(V.BOM_DETAIL, encoding="utf-8-sig")))
    return {(r["板"].replace("-", "_"), r["位号"]): r["制造型号"]
            for r in rows if "27C512" in r["制造型号"]}


def check_manifest_and_doc(ch: Checks):
    print("\n[D/E/F] manifest CSV + burn doc vs netlist/BOM recomputation")
    rows_csv = list(csv.DictReader(open(V.MANIFEST_CSV, encoding="utf-8")))
    ch.ok(len(rows_csv) == 54, "manifest has 54 rows", f"n={len(rows_csv)}")
    ch.ok(list(rows_csv[0].keys()) == MANIFEST_COLS if rows_csv else False,
          "manifest column order matches", str(list(rows_csv[0].keys())) if rows_csv else "")

    # recompute independently from netlist + BOM
    roms = V.load_roms(V.NET_FINAL)
    fresh = V.load_roms(V.NET_FRESH)
    ch.ok(len(roms) == 54 and len(fresh) == 54,
          "final+fresh netlist each have 54 ROMs",
          f"final={len(roms)} fresh={len(fresh)}")
    ch.ok(set(roms) == set(fresh), "final/fresh ROM key sets equal")
    roles = {k: V.classify(roms[k]) for k in roms}
    bom = load_bom()
    exp_rows = V.build_rows(roms, roles, bom)
    exp = {(r["board"], r["ref"]): r for r in exp_rows}
    got = {(r["board"], r["ref"]): r for r in rows_csv}
    ch.ok(len(got) == 54, "manifest keys unique", f"n={len(got)}")
    ch.ok(set(exp) == set(got), "manifest key set == netlist set",
          f"only_exp={sorted(set(exp) - set(got))[:5]} "
          f"only_csv={sorted(set(got) - set(exp))[:5]}")

    diffs = []
    for k in sorted(set(exp) & set(got)):
        for col in MANIFEST_COLS:
            a, b = str(exp[k].get(col, "")), str(got[k].get(col, ""))
            if a != b:
                diffs.append((k, col, a, b))
    ch.ok(not diffs, "manifest 54 rows every column == recompute",
          f"diffs={diffs[:5]}")

    # every image path / md5 in manifest is pinned
    mismatch = []
    for r in rows_csv:
        img = r["image"]
        if img not in EXPECTED:
            mismatch.append((r["board"], r["ref"], "unknown image", img))
            continue
        mb, mh, sz = EXPECTED[img]
        if (r["md5_bin"], r["md5_hex"], r["size"]) != (mb, mh, str(sz)):
            mismatch.append((r["board"], r["ref"], img,
                             r["md5_bin"], r["md5_hex"], r["size"]))
    ch.ok(not mismatch, "manifest md5/size == pinned EXPECTED",
          str(mismatch[:3]))

    sys_rows = sum(1 for r in rows_csv if r["scope"] == "system")
    ref_rows = sum(1 for r in rows_csv if r["scope"] == "reference")
    ch.ok(sys_rows == 52 and ref_rows == 2,
          "scope split: system 52 + B13 reference 2",
          f"system={sys_rows} reference={ref_rows}")

    # docs table cross-check
    txt = open(V.BURN_DOC, encoding="utf-8").read()
    lines = txt.splitlines()
    doc_img = {}
    for ln in lines:
        if ln.startswith("| `") and ln.count("|") >= 6:
            parts = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(parts) == 5:
                key, bp, hp, sz, mb = (x.strip("`") for x in parts)
                if key in V.IMAGES:
                    doc_img[key] = (bp, hp, sz, mb)
    ch.ok(len(doc_img) == 12, "doc image table has 12 rows", f"n={len(doc_img)}")
    img_bad = []
    for key, (bp, hp) in V.IMAGES.items():
        if key not in doc_img:
            img_bad.append((key, "missing"))
            continue
        mb = EXPECTED[key][0]
        want = (bp, hp, "65536", mb)
        if doc_img[key] != want:
            img_bad.append((key, doc_img[key], want))
    ch.ok(not img_bad, "doc image table == pinned paths/md5",
          str(img_bad[:3]))

    doc_rows = {}
    cur_board = None
    for ln in lines:
        if ln.startswith("### "):
            cur_board = ln[4:].strip()
        elif ln.startswith("| U") and cur_board:
            parts = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(parts) == 5:
                ref, role, bus, binp, md5v = parts
                doc_rows[(cur_board, ref)] = (
                    role, bus, binp.strip("`"), md5v.strip("`"))
    ch.ok(len(doc_rows) == 54, "doc sheets table has 54 rows", f"n={len(doc_rows)}")
    doc_bad = []
    for r in rows_csv:
        k = (r["board"], r["ref"])
        want = (r["role"], r["data_bus"], r["image_bin"], r["md5_bin"])
        if doc_rows.get(k) != want:
            doc_bad.append((k, doc_rows.get(k), want))
    ch.ok(not doc_bad, "doc 54 rows == manifest",
          str(doc_bad[:3]))


def check_full_verifier(ch: Checks):
    print("\n[G] full checker: tools/verify_w27c512_burn.py")
    r = subprocess.run([sys.executable, "-I",
                        os.path.join(HERE, "verify_w27c512_burn.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    ch.ok(r.returncode == 0, "verify_w27c512_burn.py exit 0", f"rc={r.returncode}")
    ch.ok("CHECKS: 197  FAIL: 0" in out,
          "verify_w27c512_burn.py CHECKS: 197 FAIL: 0",
          "" if "CHECKS:" not in out else
          [l for l in out.splitlines() if l.startswith("CHECKS:")][-1])
    ch.ok("RESULT: PASS -- all W27C512 burn mappings verified" in out,
          "verify_w27c512_burn.py RESULT: PASS")
    if r.returncode != 0 or "CHECKS: 197  FAIL: 0" not in out:
        print("---- verify_w27c512_burn.py tail ----")
        print("\n".join(out.splitlines()[-30:]))
        print("-------------------------------------")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-full", action="store_true",
                    help="skip the 197-check deep verifier (G)")
    args = ap.parse_args()

    ch = Checks()
    check_pinned_images(ch)
    tracked_bins = check_git_state(ch)
    check_manifest_and_doc(ch)
    if not args.no_full:
        check_full_verifier(ch)

    print("\n" + "=" * 60)
    print(f"tracked .bin in repo: {len(tracked_bins)}")
    print(f"burn images: 12 names / 24 files, pinned MD5 checked")
    print(f"CHECKS: {ch.n}  FAIL: {len(ch.fails)}")
    if ch.fails:
        for name, detail in ch.fails:
            print(f"  FAIL {name}: {detail}")
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS -- all burn .bin/.hex committed and all content verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
