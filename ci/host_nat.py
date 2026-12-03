import json, os, re, collections
R = r"C:\Users\mujica\flame-lab"
idx = json.load(open(os.path.join(R, "analysis", "host_index.json"), encoding="utf-8"))
exec(open(os.path.join(R, "ci", "host_fam.py"), encoding="utf-8").read().split("pk = collections")[0].split("act = ")[0])
FAM = {
 "AD": re.compile(r"(^|\.)ad\.(intl\.|india\.|rus\.)?xiaomi\.com$|adv\.sec\.(intl\.)?miui\.com$"),
 "ONETRACK": re.compile(r"^tracking\.(intl\.|india\.|rus\.|eu\.)?miui\.com$|^sdkconfig\.(intl\.|india\.|rus\.|eu\.)?xiaomi\.com$"),
 "MISTAT": re.compile(r"mistat|stat\.appmifile|^(in\.|ru\.)?event\.mi\.com"),
 "DATACOLLECT": re.compile(r"^data\.sec\.(intl\.)?miui\.com$|collect\.data\.intl\.miui\.com|mqs-log"),
 "CLOUDCTRL": re.compile(r"^(api|srv|port|flash|embed|publish|auth-engine|authbe)\.sec\.|^(tz|verify)\.sec\.xiaomi\.com$|^cdn\.exp\.xiaomi\.com$|^ab\.xiaomi\.com$|^mcc-intl"),
}
hit = collections.defaultdict(lambda: collections.defaultdict(set))
for h, v in idx.items():
    for fam, rg in FAM.items():
        if rg.search(h):
            for k, l, p in v:
                if k in ("jar", "elf"): hit[p][fam].add(h)
print("jar/elf files that carry flagged domains:", len(hit))
for p, d in sorted(hit.items()): print(" ", p, {f: len(x) for f, x in d.items()})
print("\n--- all vendor hosts (any category) found in native/jar, counts per file:")
c = collections.defaultdict(set)
for h, v in idx.items():
    if re.search(r"xiaomi|miui|\.mi\.com|micloud", h):
        for k, l, p in v:
            if k in ("jar", "elf"): c[p].add(h)
for p, s in sorted(c.items(), key=lambda x: -len(x[1]))[:25]:
    print(f"  {len(s):3d} {p}  e.g. {sorted(s)[:3]}")
