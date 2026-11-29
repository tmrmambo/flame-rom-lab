import os, re, collections
ROOT = r'C:\Users\mujica\flame-lab'
J = os.path.join(ROOT, 'jadx_src')
rx = re.compile(r'version_mismatch|account_mismatch|VersionMismatch|SoftwareMismatch|show_version_mismatch|show_device_mismatch|software_mismatch|isLockRegion|lock_region|DeviceMismatch|RegionMismatch|region_mismatch', re.I)
hits = collections.defaultdict(list)
for lab in sorted(os.listdir(J)):
    base = os.path.join(J, lab, 'sources')
    for dp, _, fns in os.walk(base):
        for fn in fns:
            if not fn.endswith('.java'): continue
            p = os.path.join(dp, fn)
            try:
                for i, l in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
                    if rx.search(l):
                        hits[lab].append((os.path.relpath(p, base).replace('\\', '/'), i, l.strip()[:220]))
            except OSError:
                pass
print('labels with hits:', {k: len(v) for k, v in hits.items()})
for lab, v in hits.items():
    for h in v[:15]: print(f'  {lab}/{h[0]}:{h[1]}: {h[2]}')

print()
print('=== Provision classes with check/verify/region/lock/version/activate in name')
pb = os.path.join(J, 'com.android.provision', 'sources')
rxn = re.compile(r'check|verify|region|lock|version|activ|mismatch|anti|guard|valid|sku|hwc|country', re.I)
for dp, _, fns in os.walk(pb):
    for fn in fns:
        if fn.endswith('.java') and rxn.search(fn):
            print('  ', os.path.relpath(os.path.join(dp, fn), pb).replace('\\', '/'))

print()
print('=== Provision: reads of Build.* / miui Build / FeatureParser / region')
rx2 = re.compile(r'Build\.(HWC|IS_INTERNATIONAL_BUILD|getRegion|getCustVariant|IS_GLOBAL|IS_CN)|getRegion\(|getCustVariant|isGlobal|IS_INTERNATIONAL|getHwc|HWC|ro\.miui|ro\.boot|ro\.product|persist\.sys', re.I)
cnt = 0
for dp, _, fns in os.walk(pb):
    for fn in fns:
        if not fn.endswith('.java'): continue
        p = os.path.join(dp, fn)
        for i, l in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
            if rx2.search(l):
                cnt += 1
                if cnt <= 45:
                    print(f'  {os.path.relpath(p, pb)}:{i}: {l.strip()[:200]}')
print('total', cnt)
