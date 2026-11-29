import csv, os, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
pk = ["com.miui.securitycore", "com.miui.securityadd", "com.xiaomi.bluetooth"]
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] in pk:
        print("INV", r["package"], {k: r[k] for k in ["sharedUserId","persistent","priv_app","n_perms","internet","n_activity","n_service","n_receiver","n_provider","n_exported","boot_receiver","n_urls","n_native_libs"]})
comp = collections.defaultdict(list)
for line in open(os.path.join(R, "bundle", "meta", "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5 and f[2] in pk: comp[f[2]].append(f)
KW = re.compile(r"boot|alarm|keep|alive|monitor|daemon|watch|job|sync|stat|track|report|upload|cloud|push|heartbeat|collect|analytic|onetrack|firebase|crash|config|update|remote|ota|download", re.I)
for p in pk:
    v = comp.get(p, [])
    print("\n==", p, "components:", collections.Counter(f[3] for f in v))
    hits = [f for f in v if f[3] in ("service", "receiver", "provider") and KW.search(f[4])]
    print("  name-keyword hits (service/receiver/provider):", len(hits))
    for f in hits[:60]:
        print("    ", f[3], f[4][-90:], "exp=", f[5] if len(f) > 5 else "")
    # receivers declaring intent actions BOOT_COMPLETED etc.
    acts = [f for f in v if f[3] == "receiver" and re.search(r"BOOT_COMPLETED|USER_PRESENT|LOCKED_BOOT|MY_PACKAGE_REPLACED|CONNECTIVITY|SCREEN_ON|SCREEN_OFF", " ".join(f[5:]))]
    print("  receivers with boot/user/connectivity/screen actions:", len(acts))
    for f in acts[:25]: print("    ", f[4][-90:])
