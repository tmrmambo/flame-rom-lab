#!/usr/bin/env bash
# Disassemble Provision.apk to smali and find the exact method(s) that use the 'Unsupported software' string ids (0x7f100395..98).
# Read-only analysis.  usage: pvsmali_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/pvsmali_out"; mkdir -p "$OUT/smali_hits"
F=/mnt/lab/system_ext/priv-app/Provision/Provision.apk
apktool d -f -r -o "$HOME/pv_smali" "$F" > "$OUT/apktool.log" 2>&1; echo "apktool rc=$?"
ls "$HOME/pv_smali" | tee "$OUT/top_ls.txt"
echo "== uses of the 4 resource ids in smali"
grep -rn -E '0x7f10039[5-8]' "$HOME/pv_smali"/smali* | tee "$OUT/id_uses.txt" | head -n 40
echo "== is there an R\$string class in the dex?"
find "$HOME/pv_smali" -name 'R$string.smali' | tee "$OUT/rstring_files.txt"
echo "== name based lookups"
grep -rn -E 'software_(version|account)_mismatch|getIdentifier' "$HOME/pv_smali"/smali* | head -n 30 | tee "$OUT/name_lookups.txt"
# copy every smali file that holds one of the ids (these are small) plus its package neighbours' names
cut -d: -f1 "$OUT/id_uses.txt" | sort -u | while read -r f; do
  case "$f" in *'R$string.smali'|*'/R.smali') continue;; esac
  mkdir -p "$OUT/smali_hits/$(dirname "${f#$HOME/pv_smali/}")"; cp "$f" "$OUT/smali_hits/${f#$HOME/pv_smali/}"
done
# for each hit file print the method that contains the id
python3 - "$OUT/id_uses.txt" > "$OUT/methods.txt" <<'PY'
import sys,re
seen=set()
for line in open(sys.argv[1]):
    p=line.split(':',2)
    if len(p)<3: continue
    f,ln=p[0],int(p[1])
    if f.endswith('R$string.smali'): 
        print('R-CLASS',f,ln); continue
    meth=None
    for i,l in enumerate(open(f,encoding='utf-8',errors='replace'),1):
        if l.startswith('.method'): cur=l.strip()
        if i==ln: meth=cur; break
    print(f.split('pv_smali/')[-1],ln,meth)
PY
cat "$OUT/methods.txt"
cd "$HERE" && tar -czf pvsmali_out.tar.gz pvsmali_out; ls -l pvsmali_out.tar.gz
