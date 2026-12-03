#!/usr/bin/env bash
# Pull original APKs out of the mounted firmware + collect everything needed to rebuild the partition image later.
# usage: apks_job.sh <firmware_url> ; list = analysis/apks_list.txt (lines: <part>|<path inside part>)
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/apks_out"; mkdir -p "$OUT/apk" "$OUT/meta"
W="$HOME/work"
# 1. the APKs (keep the relative path so the later copy-back is mechanical)
while IFS='|' read -r part path; do
  [ -z "$part" ] && continue
  src="/mnt/lab/$part$path"
  if [ -f "$src" ]; then
    mkdir -p "$OUT/apk/$part$(dirname "$path")"; cp -p "$src" "$OUT/apk/$part$path"
    echo "copied $part$path $(stat -c %s "$src")"
    d="$(dirname "$src")"; { echo "== $d"; ls -laR "$d" | head -n 40; echo "-- xattrs"; getfattr -d -m - -h "$src" "$d" 2>&1; } >> "$OUT/meta/apk_dirs.txt"
    # manifest facts (sharedUserId, resolved) for the signing decisions
    b=$(basename "$path" .apk); AAPT2="$(command -v aapt2 || ls $HOME/lab-bin/aapt2 2>/dev/null | head -n1)"
    if [ -n "$AAPT2" ]; then
      "$AAPT2" dump xmltree --file AndroidManifest.xml "$src" 2>&1 | grep -E 'sharedUserId|package=|coreApp|persistent|versionName' | head -n 8 > "$OUT/meta/$b.manifest_head.txt"
      "$AAPT2" dump resources "$src" 2>&1 | grep -E -A2 '0x7f110846' | head -n 6 >> "$OUT/meta/$b.manifest_head.txt"
    fi
  else echo "MISSING $src"; fi
done < "$HERE/analysis/apks_list.txt"
# 2. image facts: type, size, features, free space for every partition image of slot a
{
for img in "$W"/parts/*_a.img; do
  n=$(basename "$img" _a.img); echo "######## $n  file=$(file -b "$img" | cut -c1-120)  size=$(stat -c %s "$img")"
  if file -b "$img" | grep -q EROFS; then
    fsck.erofs "$img" 2>&1 | head -n 12; dump.erofs -s "$img" 2>&1 | head -n 30
  else
    tune2fs -l "$img" 2>&1 | grep -E 'Filesystem (features|volume name|UUID|magic|state|flags)|Block (size|count)|Free blocks|Inode (count|size)|Reserved|Default mount|Journal|Last mounted|Filesystem OS|Filesystem created'
    dumpe2fs -h "$img" 2>&1 | grep -iE 'shared|features' | head -n 3
  fi
done
echo "######## lpdump groups"; ls -l "$W"/parts
} > "$OUT/meta/image_facts.txt" 2>&1
# 3. SELinux contexts + fs_config that the original images were built with
mkdir -p "$OUT/meta/ctx"
for f in /mnt/lab/system/system/etc/selinux/plat_file_contexts /mnt/lab/system_ext/etc/selinux/system_ext_file_contexts /mnt/lab/product/etc/selinux/product_file_contexts /mnt/lab/vendor/etc/selinux/vendor_file_contexts /mnt/lab/odm/etc/selinux/odm_file_contexts; do
  [ -f "$f" ] && cp "$f" "$OUT/meta/ctx/" && echo "ctx $f"
done
ls /mnt/lab/system/system/etc/ 2>/dev/null | grep -iE 'fs_config|file_contexts|selinux' > "$OUT/meta/etc_system_ls.txt"
# 4. tool availability for the rebuild step
{ for t in mke2fs e2fsdroid mkfs.erofs lpmake lpunpack img2simg simg2img fsck.erofs dump.erofs setfattr getfattr mkfs.f2fs make_ext4fs; do printf '%s: ' "$t"; command -v "$t" || echo none; done; } > "$OUT/meta/tools.txt" 2>&1
tar -czf "$HERE/apks_out.tar.gz" -C "$HERE" apks_out && ls -l "$HERE/apks_out.tar.gz"
