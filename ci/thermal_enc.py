import csv, os, re, json, collections, math
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
D = os.path.join(R, "assets_out", "files", "vendor", "etc")
print("== 1. structure of the encrypted thermal files")
enc = [f for f in sorted(os.listdir(D)) if f.startswith("thermal-") and f.endswith(".conf") and f not in ("thermal-chg-only.conf", "thermal-engine.conf")]
blocks_all = {}
for f in enc:
    b = open(os.path.join(D, f), "rb").read(); n = len(b)
    blks = [b[i:i+16] for i in range(0, n - n % 16, 16)]
    rep = len(blks) - len(set(blks))
    blocks_all[f] = b
    print(f"  {f:26s} size={n:5d} mod16={n % 16:2d} mod8={n % 8} repeated_16B_blocks={rep}")
print("  common first 16 bytes among files?", len(set(b[:16] for b in blocks_all.values())), "distinct of", len(blocks_all))
print("  common last 16 bytes among files?", len(set(b[-16:] for b in blocks_all.values())), "distinct of", len(blocks_all))
print("  same size pairs:", [(a, b) for a in blocks_all for b in blocks_all if a < b and len(blocks_all[a]) == len(blocks_all[b])][:6])
print("\n== plaintext sibling that is NOT encrypted: thermal-chg-only.conf (format hint)")
print(open(os.path.join(D, "thermal-chg-only.conf"), "r", errors="replace").read()[:900])
print("\n== 2. who mentions thermal confs / decrypt in the firmware metadata")
for fname in ("elf_endpoints.jsonl",):
    for line in open(os.path.join(R, "bundle", "meta", fname), encoding="utf-8"):
        try: o = json.loads(line)
        except Exception: continue
        p = o.get("path", "")
        if re.search(r"thermal|thermald|mi_ic|mi_ric", p, re.I):
            print("  ELF", o.get("part"), p, "so_refs=", (o.get("so_refs") or [])[:20], "n_urls=", o.get("n_urls"))
print("\n== 3. filelists: thermal-related binaries and libs")
for part in ("vendor", "system_ext", "system", "odm", "product"):
    p = os.path.join(R, "bundle", "filelists", part + ".tsv")
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
        if r["type"] == "f" and re.search(r"mi_thermald|thermal_?(hal|service)|libthermal|thermalutil|thermal-engine|libmithermal|libmi_thermal|thermal.*\.so|crypt|libminzip|libmiui.*(sec|crypto)", r["path"], re.I) and not r["path"].endswith(".conf"):
            print("  ", part, r["path"], r["size"], r["selinux"][-28:])
print("\n== 4. sepolicy: thermal domain rules mention of conf/cipher")
for dp, dn, fn in os.walk(os.path.join(R, "bundle", "tree")):
    for f in fn:
        if f in ("vendor_file_contexts", "vendor_sepolicy.cil", "plat_file_contexts", "system_ext_file_contexts", "odm_file_contexts") or f.endswith("file_contexts"):
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if re.search(r"thermal", l, re.I): print("  ", p[len(R) + 1:].replace("bundle\\tree\\", ""), i, l.strip()[:150])
            except OSError: pass
