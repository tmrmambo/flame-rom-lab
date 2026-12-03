import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
M = os.path.join(R, "bundle", "meta")
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
inv = {}
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
out = []
def P(*a):
    s = " ".join(str(x) for x in a); out.append(s); print(s)
# ---------- A. packages outside our 268 and outside Google / Qualcomm
P("##### A. packages NOT in our 268 and not google/qualcomm")
oth = []
for p, r in inv.items():
    if p in act: continue
    if p.startswith(("com.google.", "com.android.overlay.", "com.qualcomm.", "com.qti.", "vendor.qti.", "org.codeaurora")): continue
    oth.append((p, r))
P("count", len(oth))
for p, r in sorted(oth):
    P(f"  {p:62s} {r['part']}{r['path'].split('/')[-1][:34]:36s} uid={(r['sharedUserId'] or '-')[:18]:18s} net={r['internet']} boot={r['boot_receiver']} pers={r['persistent']}")
# ---------- B. China / anti-fraud / security-ish names in components of ALL packages
P("\n##### B. components (all packages) whose class name looks like anti-fraud / spam / scam / fake-base-station / guard / police etc.")
pat = re.compile(r"anti.?fraud|antifraud|fraud|scam|fake.?(base|cell)|pseudo|harass|spam|police|cyber|gov\b|mps\b|guojia|national|illegal|risk.?(control|manage)|riskctrl|bsm|sms.?filter|interception|blacklist|virus|qihoo|360|tencent|tmsdk|baidu|alipay|wechat|weixin|sina|weibo|cmcc|unicom|telecom.?cn|chinamobile|cucc|ctcc|zhongan|cntrust|cnca|ifaa|soter|fido|gaode|amap|umeng|getui|jpush|igexin", re.I)
hits = collections.defaultdict(list)
for line in open(os.path.join(M, "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) < 5: continue
    if pat.search(f[4]): hits[f[2]].append((f[3], f[4]))
for p, l in sorted(hits.items(), key=lambda x: -len(x[1])):
    a = act.get(p, {}).get("action", "(outside 268)")
    P(f"  {p:48s} [{a}] {len(l)}  e.g. {[x[1].split('.')[-1] for x in l[:4]]}")
# ---------- C. China-specific SDKs / hosts in apk + elf + jar endpoint data
P("\n##### C. China-region hosts (.cn, qq, baidu, alipay, weixin, taobao, aliyun, 360, sina, bytedance cn...) and tracker SDKs")
cnh = re.compile(r"\.cn$|\.com\.cn$|qq\.com|baidu|alipay|alipayobjects|weixin|wechat|taobao|tmall|aliyun|alicdn|dingtalk|360\.|qihoo|sina|weibo|bytedance\.com|toutiao|douyin|pangolin-sdk-toutiao|snssdk|umeng|umsns|getui|igexin|jpush|jiguang|huawei|hicloud|oppo|heytap|vivo|meizu|honor|cmpassport|10086|189\.cn|10010|wo\.cn|gov\.cn|police|zhihu|bilibili|amap|autonavi|tencent|myqcloud|gtimg|map\.qq|bugly", re.I)
byhost = collections.defaultdict(set)
for fn in ("apk_endpoints.jsonl", "elf_endpoints.jsonl"):
    for line in open(os.path.join(M, fn), encoding="utf-8"):
        try: d = json.loads(line)
        except Exception: continue
        hs = set(d.get("hosts") or [])
        for u in d.get("urls") or []:
            m = re.match(r"[a-z]+://([^/:?#\s]+)", u)
            if m: hs.add(m.group(1))
        lab = d.get("package") or d.get("path")
        for h in hs:
            if cnh.search(h) and re.search(r"[a-z]", h) and "." in h: byhost[h].add(lab)
cnt = collections.Counter()
for h, s in byhost.items():
    for lab in s: cnt[lab] += 1
P("packages/files with China-region hosts:", len(cnt))
for lab, n in cnt.most_common(40):
    a = act.get(lab, {}).get("action", "(outside 268)") if lab in act else ""
    ex = sorted([h for h, s in byhost.items() if lab in s])[:4]
    P(f"  {n:3d} {lab:56s} [{a}] {ex}")
trk = collections.defaultdict(set)
for line in open(os.path.join(M, "apk_endpoints.jsonl"), encoding="utf-8"):
    try: d = json.loads(line)
    except Exception: continue
    for t in d.get("trackers") or []:
        trk[t].add(d.get("package") or d.get("path"))
P("\ntracker SDK strings per kind (package counts):", {t: len(s) for t, s in sorted(trk.items(), key=lambda x: -len(x[1]))})
for t in ("getui", "umeng", "alipay", "tencent", "baidu"):
    if t in trk: P(" ", t, sorted(trk[t])[:30])
open(os.path.join(R, "reports", "sweep2.txt"), "w", encoding="utf-8").write("\n".join(out))
