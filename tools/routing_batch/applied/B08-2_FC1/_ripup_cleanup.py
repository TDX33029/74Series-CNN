"""Rip up exactly the 2违规 nets on B08-2_FC1, with strict argv verification."""
import json
import subprocess
import sys

WINDOW = "4491a8b3-45e0-4e5b-b277-fa1d322d44f7"
PROJECT = "74CNN-BRD"
DOC = "74569a84d897032a"
NETS = ["/B08_S09_FC1/FC_BM5", "/B08_S09_FC1/FC_BM8"]

argv = [
    "easyeda", "pcb", "rip-up",
    "--window", WINDOW,
    "--project", PROJECT,
    "--doc", DOC,
]
for net in NETS:
    argv.extend(["--net", net])

# --- strict argv verification BEFORE execution ---
expected_nets = {"--net": ["/B08_S09_FC1/FC_BM5", "/B08_S09_FC1/FC_BM8"]}
assert argv[:7] == ["easyeda", "pcb", "rip-up", "--window", WINDOW, "--project", PROJECT], argv[:7]
# parse nets the same way the CLI will receive them
parsed = []
i = argv.index("--doc")
j = i + 2
while j < len(argv):
    if argv[j] != "--net":
        raise SystemExit("unexpected extra argv token: %r" % argv[j])
    parsed.append(argv[j + 1])
    j += 2
assert parsed == expected_nets["--net"], (parsed, expected_nets["--net"])
assert all(n.startswith("/B08_S09_FC1/FC_BM") for n in parsed), parsed
assert len(parsed) == 2, parsed
print("VERIFIED ARGV:", json.dumps(argv, ensure_ascii=False))
print("VERIFIED NETS:", json.dumps(parsed, ensure_ascii=False))
print("NET COUNT:", len(parsed))
if len(sys.argv) > 1 and sys.argv[1] == "--dry-run":
    print("dry-run: no write executed")
    raise SystemExit(0)

r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
print("EXIT:", r.returncode)
print("STDOUT:", r.stdout)
print("STDERR:", r.stderr)
with open("tools/routing_batch/applied/B08-2_FC1/_ripup_cleanup_result.json", "w", encoding="utf-8") as f:
    json.dump({"argv": argv, "returncode": r.returncode, "stdout": r.stdout, "stderr": r.stderr}, f, ensure_ascii=False, indent=2)
