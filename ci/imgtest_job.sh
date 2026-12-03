#!/usr/bin/env bash
# Image write-back trial (system_a.img, ext4 + shared_blocks). usage: imgtest_job.sh <firmware_url> <patched_apk_url> [--apply]
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
W="$HOME/work"; OUT="$HERE/imgtest_out"; mkdir -p "$OUT"
curl -fsSL --retry 3 -o "$W/patched.apk" "$2" || { echo "APK DOWNLOAD FAILED"; tar -czf "$HERE/imgtest_out.tar.gz" -C "$HERE" imgtest_out; exit 1; }
ls -l "$W/patched.apk" | tee "$OUT/patched.ls"; sha256sum "$W/patched.apk" | tee "$OUT/patched.sha256"
cp "$W/parts/system_a.img" "$W/system_orig.img"; cp "$W/parts/system_a.img" "$W/system_new.img"
which debugfs dumpe2fs e2fsck | tee "$OUT/tools.txt"; debugfs -V 2>&1 | head -n 2 | tee -a "$OUT/tools.txt"
python3 -u "$HERE/ci/imgtest.py" "$W/system_orig.img" "$W/system_new.img" "$W/patched.apk" /system/priv-app/HTMLViewer/HTMLViewer.apk "$OUT" ${3:-} 2>&1 | tee "$OUT/log.txt"
echo "python exit: ${PIPESTATUS[0]}" | tee -a "$OUT/log.txt"
# loop-mount the modified image read-only and read the file back through the kernel
if [ -s "$OUT/system_a.blockpatch" ]; then
  sudo mkdir -p /mnt/new && sudo mount -t ext4 -o loop,ro,noload "$W/system_new.img" /mnt/new && {
    sha256sum /mnt/new/system/priv-app/HTMLViewer/HTMLViewer.apk | tee "$OUT/kernel_readback.sha256"
    ls -la /mnt/new/system/priv-app/HTMLViewer/ /mnt/new/system/priv-app/HTMLViewer/oat/arm64 2>&1 | tee "$OUT/kernel_readback.ls"
    sudo umount /mnt/new; } || echo "KERNEL MOUNT FAILED" | tee -a "$OUT/log.txt"
fi
rm -f "$OUT/ex_all.cmd"
tar -czf "$HERE/imgtest_out.tar.gz" -C "$HERE" imgtest_out && ls -l "$HERE/imgtest_out.tar.gz"
