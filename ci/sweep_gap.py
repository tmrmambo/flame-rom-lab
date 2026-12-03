import os, collections, csv
R = r"C:\Users\mujica\flame-lab"
FL = os.path.join(R, "bundle", "filelists")
seen_elf = set(l.split("\t")[0] for l in open(os.path.join(R, "sweep_out", "elf_list.tsv"), encoding="utf-8"))
tot = collections.Counter(); miss = collections.Counter(); missdirs = collections.Counter(); ex = []
dirs_restrictive = collections.Counter()
for fn in os.listdir(FL):
    part = fn[:-4]
    for l in open(os.path.join(FL, fn), encoding="utf-8", errors="replace"):
        f = l.rstrip("\n").split("\t")
        if len(f) < 9: continue
        path, typ, mode = f[0], f[1], f[2]
        if typ == "d" and len(mode) >= 3 and (int(mode[-1]) & 5) != 5:
            dirs_restrictive[(part, path, mode, f[3], f[4])] += 1
        if typ == "f" and f[8] == "elf":
            tot[part] += 1
            rel = part + path
            if rel not in seen_elf:
                miss[part] += 1; d = "/".join(rel.split("/")[:3]); missdirs[d] += 1
                if len(ex) < 12 and part in ("system_ext", "vendor", "odm"): ex.append((rel, mode, f[3], f[4]))
print("ELF files per partition (filelists):", dict(tot))
print("ELF files NOT seen by the sweep:", dict(miss), "total", sum(miss.values()), "of", sum(tot.values()))
print("top missing dirs:", missdirs.most_common(12))
print("examples:", ex)
print("\ndirectories not world-readable+executable (part, path, mode, uid, gid):", len(dirs_restrictive))
for k in list(dirs_restrictive)[:25]: print("  ", k)
