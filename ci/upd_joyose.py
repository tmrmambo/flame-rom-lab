import json, os
R = r"C:\Users\mujica\flame-lab"
a = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in a:
    if o["pkg"] == "com.xiaomi.joyose":
        o["action"] = "DELETE"
        o["why"] = "OWNER 2026-12-03: remote performance cloud-control, delete. CONDITION: performance policy must be fixed by hand (local defaults: product/build.prop computility cpulevel/gpulevel, framepredict_dynconfig, perf configs, thermal draft) with thermal safety floor kept. V12: system_server hooks are null-safe without it; loses game boost + caps."
json.dump(a, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
p = os.path.join(R, "analysis", "DECISIONS.md"); t = open(p, encoding="utf-8").read()
if "Update 2026-12-03 d" not in t:
    t += """

## Update 2026-12-03 d (OWNER)
- com.xiaomi.joyose: DELETE (supersedes the 'keep + patch network code' decision of V12). Condition: the performance policy is then fixed by hand (design task: collect every local baseline, decide values, keep the thermal safety floor; thermal-*.conf draft still needs owner review before use). Joyose's 14 defined permissions: check no kept package still requests them (mms, aicr are on the delete list).
- com.miui.securitycenter: NOT deletable (Z1: permission UI / autostart control, traffic limit + per-app firewall, adb-install verification, app lock are only here; system hard-codes its names). Reduce to local-only by patch (B.L no-op + 3 local fixes). com.miui.securitycore: owner asks whether it can be deleted; features lost = second space, dual apps, gesture shortcuts, AI auto-brightness, maintenance mode; absence has NOT been audited (30+ hard references in system_server/Settings). Open: owner to say which of these features he uses.
- Open conflict to settle: V6 says securitycore OneTrack init (x/m.java:162) is not protected by the Intl check; U3 says it is dead on Intl.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
