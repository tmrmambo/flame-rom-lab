#!/usr/bin/env python3
"""decode_cache.py <apk> [<apk> ...]   decode each APK once (apktool, smali only, no resources) into tmp\\dec_cache\\<name>_<size>
and print the cache dir. The cache is READ-ONLY reference material; patch_apk.py --cache copies it per run."""
import os, sys, importlib.util, time
spec = importlib.util.spec_from_file_location("pa", os.path.join(os.path.dirname(os.path.abspath(__file__)), "patch_apk.py")); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
for apk in sys.argv[1:]:
    cd = pa.cache_dir(apk)
    if os.path.exists(os.path.join(cd, "apktool.yml")): print("cached", cd, flush=True); continue
    t = time.time(); print("decoding", apk, flush=True); os.makedirs(os.path.dirname(cd), exist_ok=True)
    pa.decode(apk, cd)
    n = sum(len(f) for _, _, f in os.walk(cd))
    print(f"  done {time.time()-t:.0f}s, {n} files -> {cd}", flush=True)
