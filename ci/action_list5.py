import json, os, csv, collections, re
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
UPD = {
 "com.android.thememanager": ("SILENCE-PATCH", "X2: keep, patch ThemeApplication init (util.y.j), ads (ad.h.j/e/g), ThemeSchedulerService.w/onStartJob, NetworkHelper.e; override alone insufficient; Settings/Home call its provider without try/catch"),
 "miui.systemui.plugin": ("SILENCE-PATCH", "X3: control centre itself; patch OneTrack.isDisable() -> true (+ optional g.b openConnection x5); override cannot cut it"),
 "com.xiaomi.phone": ("SILENCE-PATCH", "X1: patch p029j1.b.handleMessage + p029j1.c.b -> return-void (OneTrack + PubSub SDKs); runs inside com.android.phone, override would kill telephony service"),
 "com.miui.aod": ("KEEP", "X1: lock-screen editor + SystemUI shortcut plugin; telemetry gated off on Intl; no keep-alive"),
 "com.xiaomi.touchservice": ("DELETE", "X1: no own network code, only OneTrack intents to analytics; persistent flag only clearable by APK patch -> delete (phone test: touch, gaming)"),
 "com.xiaomi.aiasst.vision": ("DELETE", "X1: 30 KB stub with no components; all callers handle absence"),
 "com.tencent.soter.soterserver": ("DELETE", "X3: no network code, no client found in firmware; TEE side unseen -> PHONE TEST fingerprint + payment (UNSURE)"),
 "com.xiaomi.trustservice": ("DELETE", "X3: only 3 Xiaomi-cloud calls fired by init.rootpub/rotatekey/socid.sh via am start-service; fails once when missing; fallback = component-override PubCertRevise + SocidProvision. PHONE TEST face unlock, protected Notes"),
}
for o in act:
    if o["pkg"] in UPD:
        o["action"], o["why"] = UPD[o["pkg"]]; o["src"] = "X1-X3"
json.dump(act, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
# --- count patch-spec rows (MUST-MODIFY, non package-level) per package from the newest reports
spec = collections.Counter()
for lab, pk in (("V1","com.android.camera"),("V3","com.xiaomi.misettings"),("V4","com.miui.core"),("V6","com.miui.securitycore"),("V7","com.miui.securitycenter"),("V12","com.xiaomi.joyose"),("X1","com.xiaomi.phone"),("X2","com.android.thememanager"),("X3","miui.systemui.plugin"),("U4","com.miui.home"),("SE1","com.android.settings")):
    p = os.path.join(R, "reports", lab, "ledger.csv")
    try: rs = list(csv.DictReader(open(p, encoding="utf-8", errors="replace")))
    except Exception: continue
    spec[pk] = sum(1 for r in rs if (r.get("verdict") or "").strip() == "MUST-MODIFY" and "(package)" not in (r.get("target") or ""))
fields = ["pkg","part","path","net","plat","uid","action","why","src","verdict","owner"]
order = {"DELETE":0,"SILENCE-PATCH":1,"SILENCE-OVERRIDE":2,"KEEP":3,"UNSURE":4,"UNJUDGED":5}
with open(r"C:\Users\mujica\Pictures\flame\action_list.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader()
    w.writerows(sorted(act, key=lambda x: (order.get(x["action"], 9), x["net"] != "Y", x["pkg"])))
c = collections.Counter(o["action"] for o in act)
print("TOTAL", len(act), dict(c))
print("\nSILENCE-PATCH (APK must be modified + re-signed):")
for o in sorted(act, key=lambda x: x["pkg"]):
    if o["action"] == "SILENCE-PATCH":
        print(f"  {o['pkg']:34s} {('PLAT' if o['plat']=='PLATFORM' else o['plat'] or '-'):9s} uid={o['uid'] or '-':22s} patch-spec rows={spec.get(o['pkg'], '?')}")
print("\nSILENCE-OVERRIDE:", ", ".join(o["pkg"] for o in act if o["action"] == "SILENCE-OVERRIDE"))
dl = [o for o in act if o["action"] == "DELETE"]
print("\nDELETE:", len(dl), "| networked:", sum(1 for o in dl if o["net"] == "Y"), "| platform-signed:", sum(1 for o in dl if o["plat"] == "PLATFORM"), "| shares android.uid.*:", sum(1 for o in dl if (o["uid"] or "").startswith("android.uid")))
print("still open:", [o["pkg"] for o in act if o["action"] in ("UNSURE", "UNJUDGED")])
# owner-confirmed vs analysis-recommended deletions
own = [o["pkg"] for o in act if o["action"] == "DELETE" and o.get("owner") == "YES"]
print("owner-confirmed deletes:", own)
# deletions that need a companion cleanup: packages that define permissions others request (so users of them keep a definer?)
