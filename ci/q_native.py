import json, os, re
R = r"C:\Users\mujica\flame-lab"
want = ("miupdater", "micd", "miuserfsd", "misctrl", "mifaced", "/mtb", "xiaomi_extend_cmd", "xiaomi_cellinfo_test", "mini-keyctl", "shelld", "hypsys_system", "millet_monitor")
for line in open(os.path.join(R, "bundle", "meta", "elf_endpoints.jsonl"), encoding="utf-8"):
    d = json.loads(line); p = d.get("path", "")
    if any(p.endswith(w) or w in p for w in want):
        libs = [x for x in (d.get("so_refs") or []) if re.search(r"ssl|curl|crypto|net|http|resolv|cares|binder|mi", x)]
        print(f"{d['part']}{p}\n    n_urls={d.get('n_urls')} hosts={(d.get('hosts') or [])[:6]} urls={(d.get('urls') or [])[:3]}\n    net/crypto-ish libs={libs[:8]} trackers={d.get('trackers')}")
# who starts them: rc stanzas
rc = [l.rstrip("\n").split("\t") for l in open(os.path.join(R, "sweep_out", "rc_services.tsv"), encoding="utf-8")][1:]
print("\nrc stanzas for these:")
for r in rc:
    if any(w.strip("/") in r[1] for w in want): print("  ", r[0], r[1], "user=" + r[3], "class=" + r[4], "flags=" + r[5], r[7].split("/")[-1])
# init triggers (properties) that start the root helpers
import glob
for f in glob.glob(os.path.join(R, "bundle", "tree", "system_ext", "etc", "init", "init.miui.ext.rc")):
    t = open(f, encoding="utf-8", errors="replace").read().split("\n")
    for i, l in enumerate(t):
        if re.search(r"shelld|su_daemon|mqsasd|miupdater|micd|miuserfsd", l): print("  init.miui.ext.rc:%d: %s" % (i + 1, l.strip()[:150]))
