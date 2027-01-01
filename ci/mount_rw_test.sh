#!/usr/bin/env bash
# mount_rw_test.sh <firmware_url>
#
# ONE-SHOT VALIDATION, not a build step. Owner proposed (2027-01-01) a simpler alternative to
# analysis/reports/firmware_repack/system_partition_delete_design.md's debugfs-surgery plan for
# editing system_a.img (ext4 + shared_blocks): just `mount -o loop,rw`, do normal file ops (cp
# overwrite / rm delete), `umount`, and let the kernel ext4 driver handle inode/data-block
# freeing and shared_blocks copy-on-write itself. This has NEVER been tried in this project --
# every prior system_a.img job (imgtest_job.sh, trial_super.sh, prep_mount.sh) only ever mounted
# it `-o loop,ro,noload`. This script is the real test, run against a disposable COPY of the
# real system_a.img (never the copy any other step depends on -- lpunpack's own parts/ dir in
# this job's own $HOME/work is private to this job run).
#
# Why this might not work at all: EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS is a RO_COMPAT feature.
# By ext4's own compat rules, a kernel driver that does NOT recognize an RO_COMPAT feature bit
# MUST refuse a read-write mount of that filesystem (it may still mount it read-only). So the
# very first thing this script proves or disproves is whether ubuntu-latest's kernel ext4 driver
# even recognizes shared_blocks for RW at all -- if not, `mount -o loop,rw` will either fail
# outright or the kernel will silently force it read-only (checked explicitly below, not assumed
# from the exit code alone).
set -uo pipefail
URL="${1:?firmware url required}"
BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
HERE="$PWD"; W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/mounttest_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

log "== 1. download + extract super.img"
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" \
  || { log "DOWNLOAD FAILED"; exit 1; }
tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/super.img' && rm -f fw.tgz

log "== 2. super: sparse -> raw -> lpunpack"
if file images/super.img | grep -qi sparse; then
  simg2img images/super.img super.raw || { log "simg2img FAILED"; exit 1; }
else
  mv images/super.img super.raw
fi
mkdir -p parts; lpunpack super.raw parts > "$OUT/lpunpack.txt" 2>&1
log "lpunpack exit=$?"
[ -s parts/system_a.img ] || { log "system_a.img MISSING after lpunpack -- cannot test"; exit 1; }

log "== 3. make a disposable copy (never touches the original parts/system_a.img)"
cp parts/system_a.img "$W/system_rwtest.img"
orig_size=$(stat -c %s "$W/system_rwtest.img")
orig_sha=$(sha256sum "$W/system_rwtest.img" | cut -d' ' -f1)
log "copy made: $orig_size bytes sha256=$orig_sha"
dumpe2fs -h "$W/system_rwtest.img" > "$OUT/dumpe2fs_before.txt" 2>&1
grep -i 'feature\|free blocks\|free inodes' "$OUT/dumpe2fs_before.txt" | tee -a "$OUT/log.txt"

log "== 4. baseline e2fsck -fn on the untouched copy (sanity: must already be clean)"
e2fsck -fn "$W/system_rwtest.img" > "$OUT/e2fsck_baseline.txt" 2>&1
base_rc=$?
log "baseline e2fsck exit=$base_rc (0 or 1 = clean per e2fsck convention; see e2fsck_baseline.txt)"

log "== 5. mount -o loop,rw (THE question this script exists to answer)"
mkdir -p "$W/mnt_rw"
sudo mount -t ext4 -o loop,rw "$W/system_rwtest.img" "$W/mnt_rw" 2>&1 | tee "$OUT/mount_stdout.txt"
mount_rc=${PIPESTATUS[0]}
log "mount exit=$mount_rc"
if ! mountpoint -q "$W/mnt_rw"; then
  log "MOUNT FAILED OUTRIGHT -- rw loop mount of shared_blocks ext4 is not usable on this runner"
  log "capturing dmesg + kernel/ext4 module info + a manual losetup retry to pin the exact cause"
  dmesg | tail -n 80 > "$OUT/dmesg_after_mount_fail.txt" 2>&1 || echo "dmesg not available/permitted" >> "$OUT/dmesg_after_mount_fail.txt"
  uname -a > "$OUT/kernel_version.txt" 2>&1
  cat /proc/filesystems | grep -i ext4 >> "$OUT/kernel_version.txt" 2>&1 || true
  modinfo ext4 2>&1 | head -n 5 >> "$OUT/kernel_version.txt" || true
  log "--- manual losetup + mount retry (rules out the combined 'loop' option itself) ---"
  LOOPDEV=$(sudo losetup --find --show "$W/system_rwtest.img")
  log "losetup attached $LOOPDEV"
  sudo mount -t ext4 -o rw "$LOOPDEV" "$W/mnt_rw" 2>&1 | tee "$OUT/manual_mount_stdout.txt"
  manual_rc=${PIPESTATUS[0]}
  log "manual mount (no 'loop' option, explicit losetup) exit=$manual_rc"
  if mountpoint -q "$W/mnt_rw"; then
    log "manual losetup+mount SUCCEEDED where 'mount -o loop,rw' failed -- the 'loop' convenience option itself was the problem, not the filesystem/feature"
    sudo umount "$W/mnt_rw"
  else
    dmesg | tail -n 40 >> "$OUT/dmesg_after_mount_fail.txt" 2>&1 || true
  fi
  sudo losetup -d "$LOOPDEV" 2>/dev/null || true
  e2fsck -fn "$W/system_rwtest.img" > "$OUT/e2fsck_after_mountfail.txt" 2>&1 || true
  log "dmesg tail:"; cat "$OUT/dmesg_after_mount_fail.txt" | tee -a "$OUT/log.txt"
  tar -czf "$HERE/mounttest_out.tar.gz" -C "$HERE" mounttest_out
  if [ "${manual_rc:-1}" -eq 0 ] && mountpoint -q "$W/mnt_rw" 2>/dev/null; then
    echo "RESULT=MOUNT_FAILED_BUT_MANUAL_LOSETUP_WORKED" >> "$OUT/RESULT.txt"
  else
    echo "RESULT=MOUNT_FAILED" >> "$OUT/RESULT.txt"
  fi
  exit 0
fi
# Did the kernel silently downgrade to read-only instead of failing outright? Check the real
# mount table, not just our own requested flags.
mount | grep " $W/mnt_rw " | tee "$OUT/mount_table_entry.txt"
if mount | grep " $W/mnt_rw " | grep -qw ro; then
  log "MOUNTED READ-ONLY (kernel silently downgraded rw->ro) -- rw path is NOT usable"
  sudo umount "$W/mnt_rw"
  tar -czf "$HERE/mounttest_out.tar.gz" -C "$HERE" mounttest_out
  echo "RESULT=FORCED_READONLY" >> "$OUT/RESULT.txt"
  exit 0
fi
log "mounted read-write, confirmed via /proc/mounts"

log "== 6. pick two real, ordinary files inside the mount to test on"
mapfile -t CANDIDATES < <(sudo find "$W/mnt_rw" -type f -size +2k -size -2M 2>/dev/null | sed -n '37p;211p;500p;900p;1500p' | grep -v '^$')
if [ "${#CANDIDATES[@]}" -lt 2 ]; then
  mapfile -t CANDIDATES < <(sudo find "$W/mnt_rw" -type f -size +2k -size -2M 2>/dev/null | head -n 5)
fi
TARGET_OVERWRITE="${CANDIDATES[0]:-}"
TARGET_DELETE="${CANDIDATES[1]:-}"
log "overwrite target: $TARGET_OVERWRITE"
log "delete target:    $TARGET_DELETE"
if [ -z "$TARGET_OVERWRITE" ] || [ -z "$TARGET_DELETE" ]; then
  log "could not pick two candidate files -- aborting test (not a mount failure, a test-setup failure)"
  sudo umount "$W/mnt_rw"
  tar -czf "$HERE/mounttest_out.tar.gz" -C "$HERE" mounttest_out
  echo "RESULT=NO_CANDIDATES" >> "$OUT/RESULT.txt"
  exit 0
fi
before_overwrite_sha=$(sudo sha256sum "$TARGET_OVERWRITE" | cut -d' ' -f1)
before_overwrite_size=$(sudo stat -c %s "$TARGET_OVERWRITE")

log "== 7. overwrite (cp a different-sized payload over it, like a real patched-APK swap)"
sudo sh -c "head -c 12345 /dev/urandom > '$TARGET_OVERWRITE.newcontent'"
sudo cp -p "$TARGET_OVERWRITE.newcontent" "$TARGET_OVERWRITE"
sudo rm -f "$TARGET_OVERWRITE.newcontent"
after_overwrite_sha=$(sudo sha256sum "$TARGET_OVERWRITE" | cut -d' ' -f1)
after_overwrite_size=$(sudo stat -c %s "$TARGET_OVERWRITE")
log "overwrite: size $before_overwrite_size -> $after_overwrite_size, sha $before_overwrite_sha -> $after_overwrite_sha"

log "== 8. delete"
before_delete_exists=$([ -f "$TARGET_DELETE" ] && echo yes || echo no)
sudo rm -f "$TARGET_DELETE"
after_delete_exists=$([ -f "$TARGET_DELETE" ] && echo yes || echo no)
log "delete: existed before=$before_delete_exists, exists after=$after_delete_exists"

log "== 9. umount"
sync
sudo umount "$W/mnt_rw"
umount_rc=$?
log "umount exit=$umount_rc"

log "== 10. e2fsck -fn on the modified copy (the real verdict)"
new_size=$(stat -c %s "$W/system_rwtest.img")
e2fsck -fn "$W/system_rwtest.img" > "$OUT/e2fsck_after.txt" 2>&1
fsck_rc=$?
log "e2fsck -fn after edit: exit=$fsck_rc, image size $orig_size -> $new_size bytes"
log "e2fsck output:"; cat "$OUT/e2fsck_after.txt" | tee -a "$OUT/log.txt"

# e2fsck exit code convention: 0=clean, 1=errors corrected (non-destructive run with -n means
# it only REPORTS what it would fix, does not actually fix anything) -- so for a `-n` (no-write)
# run, exit 0 is the only truly clean result; exit 1 means it found something it WOULD have
# fixed, i.e. NOT clean. >=2 is worse. Record this plainly rather than treating 1 as "fine".
if [ "$fsck_rc" -eq 0 ]; then
  VERDICT=CLEAN
elif [ "$fsck_rc" -eq 1 ]; then
  VERDICT=DIRTY_WOULD_FIX
else
  VERDICT=SEVERE_ERROR
fi
log "VERDICT=$VERDICT"

log "== 11. re-mount read-only and confirm the changes are really there via the kernel (not just debugfs/e2fsck's own view)"
mkdir -p "$W/mnt_verify"
sudo mount -t ext4 -o loop,ro,noload "$W/system_rwtest.img" "$W/mnt_verify" 2>&1 | tee -a "$OUT/log.txt"
if mountpoint -q "$W/mnt_verify"; then
  kernel_overwrite_sha=$(sudo sha256sum "$TARGET_OVERWRITE" 2>/dev/null | cut -d' ' -f1)
  kernel_delete_exists=$([ -f "$TARGET_DELETE" ] && echo yes || echo no)
  log "kernel read-back after remount: overwrite sha=$kernel_overwrite_sha (expect $after_overwrite_sha), delete target exists=$kernel_delete_exists (expect no)"
  sudo umount "$W/mnt_verify"
fi

{
  echo "RESULT=$VERDICT"
  echo "mount_rc=$mount_rc umount_rc=$umount_rc fsck_rc=$fsck_rc baseline_fsck_rc=$base_rc"
  echo "orig_size=$orig_size new_size=$new_size"
  echo "overwrite_target=$TARGET_OVERWRITE before_sha=$before_overwrite_sha after_sha=$after_overwrite_sha"
  echo "delete_target=$TARGET_DELETE before_exists=$before_delete_exists after_exists=$after_delete_exists"
} > "$OUT/RESULT.txt"
cat "$OUT/RESULT.txt"

cd "$HERE"
tar -czf mounttest_out.tar.gz mounttest_out
log "DONE"
