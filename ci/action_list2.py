import csv, os, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
print("== MUST-MODIFY rows per report (these are the concrete patch specs)")
tot = 0
for lab in ["U1","U3","U4","V1","V2","V3","V4","V5","V6","V7","V9","V10","V11","V12","W1","SE1"]:
    p = os.path.join(R, "reports", lab, "ledger.csv")
    try: rs = list(csv.DictReader(open(p, encoding="utf-8", errors="replace")))
    except Exception: print(lab, "unreadable"); continue
    mm = [r for r in rs if (r.get("verdict") or "").strip() == "MUST-MODIFY"]
    tot += len(mm)
    print(f"  {lab:4s} rows={len(rs):3d}  MUST-MODIFY={len(mm):2d}   e.g. " + " | ".join((r.get("target") or "")[:46] for r in mm[:2]))
print("  total patch-spec rows:", tot)
# owner-method-order correction of the action list from the explicit reports
PATCH = {
 "com.android.camera": "V1: 6 patch specs (OneTrack init, daily upload job, cloud config getData2, self-update, Crashlytics)",
 "com.xiaomi.misettings": "V3: OneTrack in Application.onCreate + PeriodWorker; keep package (Settings crashes if missing)",
 "com.miui.core": "V4: x0.a URL builder (eng.miui.xiaomi.com) + boot receivers",
 "com.miui.securitycore": "V6: ~10 methods, ungated OneTrack init (x/m.java:162)",
 "com.miui.securitycenter": "V7: u0.b() gate + StatManager/Firebase init + ads layout V6.a.e + common.net.a.a",
 "com.xiaomi.joyose": "V12: patch only the network code (f/h.java CloudStrategy, teg/config/f, control/n.java upload)",
 "com.miui.home": "U4: FinderController -> privacy.api.intl.miui.com (owner prefers source patch over hosts)",
 "com.android.settings": "SE1: HeartbeatJobService/CloudDeviceStatus (override first, patch only if override fails on phone)",
 "com.xiaomi.phone": "V5: provisional MUST-MODIFY (AMap SDK, ad host, SelfUpgradeReceiver)",
}
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in act:
    if o["pkg"] in PATCH and o["action"] not in ("DELETE",):
        o["action"] = "SILENCE-PATCH"; o["why"] = PATCH[o["pkg"]]
    if o["pkg"] == "com.miui.misightservice" or o["pkg"] == "com.miui.daemon":
        o["why"] = "SD/V8: disable by override; daemon is also 'persistent' protected in ProcessPolicy (jar patch)"
    if o["pkg"] == "com.xiaomi.finddevice":
        o["action"] = "DELETE"; o["why"] = "SA/U2: delete with the account group (planned)"
fields = ["pkg","part","path","net","plat","uid","action","why","src","verdict","owner"]
w = csv.DictWriter(open(r"C:\Users\mujica\Pictures\flame\action_list.csv", "w", newline="", encoding="utf-8-sig"), fieldnames=fields, extrasaction="ignore")
w.writeheader(); w.writerows(sorted(act, key=lambda x: (x["action"], x["net"] != "Y", x["pkg"])))
json.dump(act, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
c = collections.Counter((o["net"] == "Y", o["action"]) for o in act)
print("\n== corrected counts (268 Xiaomi/AOSP-family packages)")
for net in (True, False):
    print(" networked:" if net else " no INTERNET perm:")
    for (n, a), k in sorted(c.items(), key=lambda x: x[0][1]):
        if n == net: print(f"    {a:18s} {k}")
print("\n== DELETE list (networked), by group")
dl = [o["pkg"] for o in act if o["action"] == "DELETE" and o["net"] == "Y"]
print("   ", len(dl)); print("   ", ", ".join(dl))
print("\n== DELETE list (no INTERNET perm)")
print("   ", ", ".join(o["pkg"] for o in act if o["action"] == "DELETE" and o["net"] != "Y"))
print("\n== SILENCE-OVERRIDE (keep, no APK edit)")
print("   ", ", ".join(o["pkg"] for o in act if o["action"] == "SILENCE-OVERRIDE"))
print("\n== UNSURE / UNJUDGED")
print("   ", ", ".join(f"{o['pkg']}" for o in act if o["action"] in ("UNSURE", "UNJUDGED")))
