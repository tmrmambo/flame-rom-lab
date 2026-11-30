import json, os, csv, collections
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
AOSP15 = ["com.android.apps.tag","com.android.bookmarkprovider","com.android.calllogbackup","com.android.cameraextensions","com.android.dreams.basic",
          "com.android.mtp","com.android.musicfx","com.android.providers.blockednumber","com.android.providers.contactkeys","com.android.providers.media",
          "com.android.providers.userdictionary","com.android.security.fsverity_metadata.system","com.android.sharedstoragebackup","com.android.soundpicker",
          "com.android.wallpaperbackup"]
n = 0
for o in act:
    if o["pkg"] in AOSP15:
        o["action"] = "KEEP"
        o["why"] = "plain AOSP component: no INTERNET permission, no Xiaomi-named components in its manifest (manifest-level judgement only, not decompiled)"
        if o["pkg"] == "com.android.security.fsverity_metadata.system":
            o["why"] += "; BuildManifest.apk holds fs-verity digests: do NOT modify or delete (what enforces it is unverified: phone test)"
        if o["pkg"] in ("com.android.mtp", "com.android.providers.media", "com.android.soundpicker"):
            o["why"] += "; uid android.media shared with providers.downloads (which has INTERNET), so it inherits network access: AOSP media stack, keep"
        n += 1
json.dump(act, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
fields = ["pkg","part","path","net","plat","uid","action","why","src","verdict","owner"]
w = csv.DictWriter(open(r"C:\Users\mujica\Pictures\flame\action_list.csv", "w", newline="", encoding="utf-8-sig"), fieldnames=fields, extrasaction="ignore")
w.writeheader(); w.writerows(sorted(act, key=lambda x: (x["action"], x["net"] != "Y", x["pkg"])))
print("updated", n, dict(collections.Counter(o["action"] for o in act)))
print("still open:", [o["pkg"] for o in act if o["action"] in ("UNSURE", "UNJUDGED")])
