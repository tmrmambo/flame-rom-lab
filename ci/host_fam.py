import json, os, re, collections, csv
R = r"C:\Users\mujica\flame-lab"
idx = json.load(open(os.path.join(R, "analysis", "host_index.json"), encoding="utf-8"))
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
FAM = {
 "AD":      re.compile(r"(^|\.)ad\.(intl\.|india\.|rus\.)?xiaomi\.com$|adv\.sec\.(intl\.)?miui\.com$|monitor-check\.ad"),
 "ONETRACK":re.compile(r"^tracking\.(intl\.|india\.|rus\.|eu\.)?miui\.com$|^sdkconfig\.(intl\.|india\.|rus\.|eu\.)?xiaomi\.com$|^miuiboot\.tracking|^om\.tracking"),
 "MISTAT":  re.compile(r"mistat|stat\.appmifile|^event\.(c\.)?mi\.com$|^(in|ru)\.event\.mi\.com|ams\.event|ams-upload|tracker\.(ai\.xiaomi|xiaomixiaoai)\.com$"),
 "DATACOLLECT": re.compile(r"^data\.sec\.(intl\.)?miui\.com$|collect\.data\.intl\.miui\.com|mqs-log|^bugreport\.xiaomi\.net"),
 "CLOUDCTRL": re.compile(r"^(api|srv|port|flash|embed|publish|transfer|auth-engine|authbe|gamebox|gamespace|virus-engine)\.sec\.|^(tz|verify)\.sec\.xiaomi\.com$|^cdn\.exp\.xiaomi\.com$|^ab\.xiaomi\.com$|^mcc-intl\.inf\.miui\.com$|cloudcontrol\.xiaomixiaoai|grayconfig\.xiaomixiaoai|^api\.miui\.security\.xiaomi\.com$"),
 "FIREBASE":re.compile(r"firebaseio\.com$"),
}
pk = collections.defaultdict(lambda: collections.defaultdict(set))
for h, v in idx.items():
    for fam, rg in FAM.items():
        if rg.search(h):
            for k, l, p in v:
                if k == "apk" and l:
                    pk[l.split()[0]][fam].add(h)
print("packages with at least one flagged-family domain:", len(pk))
order = ["DELETE", "SILENCE-PATCH", "SILENCE-OVERRIDE", "KEEP", "(not in our 268: Google/Qualcomm/other)"]
fams = list(FAM)
res = collections.defaultdict(list)
for p, d in pk.items():
    a = act.get(p, {}).get("action") or "(not in our 268: Google/Qualcomm/other)"
    res[a].append((p, d))
for a in order:
    lst = sorted(res.get(a, []), key=lambda x: -sum(len(v) for v in x[1].values()))
    print(f"\n=== {a}: {len(lst)}   columns: " + " ".join(f[:5] for f in fams))
    for p, d in lst:
        print(f"  {p:46s} " + " ".join(str(len(d.get(f, ()))) for f in fams))
json.dump({p: {f: sorted(v) for f, v in d.items()} for p, d in pk.items()}, open(os.path.join(R, "analysis", "family_hits.json"), "w"), ensure_ascii=False)
