import json, os, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
FIX = {
 "com.tencent.soter.soterserver": ("KEEP", "X3 recheck: 0 network code in the APK (INTERNET declared, unused). Only reason to delete was 'persistent'. Talks to the TEE (Soter/biometric attestation): deleting it is an unseen TEE risk for no privacy gain"),
 "com.xiaomi.trustservice": ("SILENCE-OVERRIDE", "X3 recheck: only 2 services touch the network (rootpub.PubCertRevise, ota.SocidProvision, fired by init.*.sh via am start-service); disable those two by component-override. The package itself does remote/watch unlock, secure camera, Notes encryption, so it stays"),
}
for o in act:
    if o["pkg"] in FIX: o["action"], o["why"] = FIX[o["pkg"]]; o["src"] = "recheck"
json.dump(act, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
print(dict(collections.Counter(o["action"] for o in act)))
dl = sorted([o for o in act if o["action"] == "DELETE"], key=lambda x: x["pkg"])
print(len(dl), "deletes\n")
for o in dl:
    print(f"{o['pkg']}|net={o['net']}|uid={(o['uid'] or '-')[:14]}|{o['src']}|{(o['why'] or '')[:190]}")
