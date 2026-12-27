import sys, os

dex_list_path = sys.argv[1]
java_sources_root = sys.argv[2]  # e.g. jadx_src/com.android.provision.withres/sources
prefix = sys.argv[3]  # e.g. Lcom/android/provision

lines = open(dex_list_path, encoding='utf-8').read().splitlines()
tops = set()
for l in lines:
    if not l.startswith(prefix):
        continue
    inner = l[1:-1]
    top = inner.split('$')[0]
    tops.add(top)

missing = []
present = []
for t in sorted(tops):
    rel = t + '.java'  # t already like com/android/provision/Foo
    full = os.path.join(java_sources_root, rel)
    if os.path.exists(full):
        present.append(t)
    else:
        missing.append(t)

print("total unique top-level classes expected:", len(tops))
print("present .java files:", len(present))
print("MISSING .java files:", len(missing))
for m in missing:
    print("  MISSING:", m)
