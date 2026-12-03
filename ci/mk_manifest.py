import os, json, hashlib, zipfile, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
rep = {r["package"]: r for r in json.load(open(os.path.join(R, "out", "build", "build_report.json")))}
ver = {r["package"]: r for r in json.load(open(os.path.join(R, "out", "build", "build_report_verify.json")))} if os.path.exists(os.path.join(R, "out", "build", "build_report_verify.json")) else {}
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
rows = []
for pkg in sorted(rep):
    p = os.path.join(R, "out", "build", pkg + ".apk")
    if not os.path.exists(p): continue
    sp = json.load(open(os.path.join(R, "analysis", "patches", pkg + ".json"), encoding="utf-8"))
    v = rep[pkg].get("verified_all"); v2 = ver.get(pkg, {}).get("verified_all")
    ok = bool(v) or bool(v2)
    rows.append((pkg, inv[pkg]["part"], inv[pkg]["path"], int(inv[pkg]["size"]), os.path.getsize(p), sha(p), len(sp["patches"]), ", ".join(rep[pkg].get("entries_changed", [])), "yes" if ok else "NO"))
md = ["# Patched APK build manifest (2026-12-04)", "",
      "Built by ci\\build_all.py from the ORIGINAL apks (HyperOS 3.0.303.0.WGUINXM) with analysis\\patches\\<pkg>.json, signed with the local key (cert sha256 30:B4:F9:9B...).",
      "Verification = the output APK was decoded again and every patched method contains exactly the intended instructions; every changed dex keeps its class count; no non-dex entry changed.",
      "NOT verified: ART bytecode verification, runtime behaviour, the self-sign + allow-list route on a phone.", "",
      "| package | partition path | original bytes | patched bytes | patches | changed dex | verified | sha256 |", "|---|---|---|---|---|---|---|---|"]
for r in rows: md.append(f"| {r[0]} | {r[1]}{r[2]} | {r[3]} | {r[4]} | {r[6]} | {r[7]} | {r[8]} | {r[5]} |")
md += ["", "Not in this table: com.android.htmlviewer (pilot, GitHub release pilot-htmlviewer-1, sha256 CF7E2C49...), com.android.settings (not patched), com.android.phone (not patched).", ""]
open(os.path.join(R, "analysis", "BUILD_MANIFEST.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md))
print("\n".join(md[8:8 + len(rows)]))
print("verified:", sum(1 for r in rows if r[8] == "yes"), "of", len(rows))
