import csv, json, os, re, collections, time
R = r'C:\Users\mujica\flame-lab'
A = os.path.join(R, 'analysis')
plan = list(csv.DictReader(open(os.path.join(A, 'PLAN_SIGNING.csv'), encoding='utf-8')))
act = {}
for p in plan:
    act.setdefault(p['target'], p)
rm = {t for t, p in act.items() if p['action'] == 'REMOVE'}
chk = {t for t, p in act.items() if p['signed_by'] == 'platform' and p['action'] in ('REMOVE', 'DISABLE', 'STUB', 'HOLD')} | {t for t in rm if act[t]['signed_by'] == 'other'}
man = {}
for l in open(os.path.join(R, 'bundle', 'meta', 'manifests.jsonl'), encoding='utf-8'):
    d = json.loads(l)
    if d.get('package'): man[d['package']] = d
chk = {t for t in chk if t in man}
tok = {}
for t in chk:
    tok[t] = t
    for c in man[t].get('components', []):
        for a in (c.get('authorities') or '').split(';'):
            if a: tok[a] = t
print('targets', len(chk), 'tokens', len(tok), flush=True)
ID = re.compile(r'(?<![A-Za-z0-9_.])[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+')

def hit(ident):
    if ident in tok: return tok[ident]
    i = ident.rfind('.')
    while i > 0:
        ident = ident[:i]
        if ident in tok: return tok[ident]
        i = ident.rfind('.')
    return None

refs = collections.defaultdict(lambda: collections.defaultdict(list))
t0 = time.time(); nf = 0
J = os.path.join(R, 'jadx_src')
for lab in sorted(os.listdir(J)):
    if lab in rm: continue
    base = os.path.join(J, lab, 'sources')
    for dp, _, fns in os.walk(base):
        for fn in fns:
            if not fn.endswith('.java') or fn == 'R.java': continue
            nf += 1
            p = os.path.join(dp, fn)
            try:
                txt = open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            found = {}
            for m in ID.finditer(txt):
                t = hit(m.group(0))
                if t and t != lab and t not in found:
                    found[t] = m.start()
            for t, pos in found.items():
                if len(refs[t][lab]) < 4:
                    ln = txt.count('\n', 0, pos) + 1
                    s = txt.rfind('\n', 0, pos) + 1; e = txt.find('\n', pos)
                    refs[t][lab].append((os.path.relpath(p, base).replace('\\', '/'), ln, txt[s:e].strip()[:150]))
    print(f'  scanned {lab} ({nf} files, {int(time.time()-t0)}s)', flush=True)
bund = collections.defaultdict(lambda: collections.defaultdict(list))
for sub in ('manifests', 'tree'):
    for dp, _, fns in os.walk(os.path.join(R, 'bundle', sub)):
        for fn in fns:
            p = os.path.join(dp, fn)
            try:
                if os.path.getsize(p) > 1_500_000: continue
                txt = open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            rel = os.path.relpath(p, os.path.join(R, 'bundle')).replace('\\', '/')
            if sub == 'manifests':
                parts = rel.split('/')
                owner = next((pk for pk, d in man.items() if d['part'] == parts[1] and rel.endswith(d['path'].lstrip('/') + '.txt')), None)
                if owner in rm: continue
            seen = set()
            for m in ID.finditer(txt):
                t = hit(m.group(0))
                if t and t not in seen:
                    seen.add(t)
                    if len(bund[t][sub]) < 6: bund[t][sub].append(rel)
perm_users = {}
for t in chk:
    dp = set(man[t].get('defined_perms', []))
    if dp:
        us = [pk for pk, d in man.items() if pk != t and pk not in rm and dp & set(d.get('perms', []))]
        if us: perm_users[t] = us
res = []
for t in sorted(chk):
    r = refs.get(t, {}); b = bund.get(t, {}); pu = perm_users.get(t, [])
    xml_only = [x for x in b.get('tree', []) if 'permissions' in x or 'sysconfig' in x or 'default-permissions' in x or 'preferred' in x]
    res.append({'target': t, 'action': act[t]['action'], 'tier': act[t]['tier'], 'signed_by': act[t]['signed_by'], 'uid': man[t].get('sharedUserId', ''),
                'code_ref_labels': sorted(r.keys()), 'n_code_refs': sum(len(v) for v in r.values()),
                'manifest_refs': b.get('manifests', []), 'tree_refs': b.get('tree', []), 'xml_to_clean': xml_only,
                'perm_users_kept': pu[:12], 'n_perm_users': len(pu), 'samples': {k: v[:2] for k, v in list(r.items())[:6]}})
json.dump(res, open(os.path.join(A, 'removal_refs.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
clean = [x for x in res if not x['code_ref_labels'] and not x['manifest_refs'] and not x['n_perm_users']]
print('RESULT targets', len(res), ' no dependents found (code/manifest/permission):', len(clean))
print('  clean REMOVE', sum(1 for x in clean if x['action'] == 'REMOVE'), ' clean DISABLE/STUB/HOLD', sum(1 for x in clean if x['action'] != 'REMOVE'))
for x in res:
    if x in clean: continue
    print(f"  {x['tier']:<3}{x['action']:<8}{x['target']:<40} code={x['code_ref_labels'][:4]} manifests={len(x['manifest_refs'])} perm_users={x['n_perm_users']}")

