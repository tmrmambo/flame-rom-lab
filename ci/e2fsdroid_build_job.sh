#!/usr/bin/env bash
# e2fsdroid_build_job.sh
#
# FOLLOW-UP 2027-01-02 (owner's request, build-cache step before the AVB-footer-parity
# comparison): build-ONLY job, extracted out of ci/e2fsdroid_job.sh's own step 0. Builds
# mke2fs/e2fsdroid from LonelyFool/e2fsdroid_and_mke2fs (the same vendored e2fsprogs 1.45.4,
# with all 4 real build-time fixes already confirmed across two prior sessions: commit
# 9194f37a's 3 fixes + e4f4b643's 1 fix -- see analysis/DECISIONS.md), then packages the two
# resulting binaries as a standalone artifact so they can be uploaded as a GitHub Release asset
# and downloaded by later CI runs instead of rebuilding from source every time.
#
# This job does NOT run the feasibility test itself (no firmware download, no system_a.img
# handling) -- it only builds the toolchain. ci/e2fsdroid_job.sh (and, after the production
# switch, ci/repack_job.sh) download the resulting release asset first and only fall back to
# this same build routine if the download fails, so the 4 build-time fixes stay a documented,
# one-time cost rather than a per-run one -- they do NOT eliminate any of the separate 7
# run-time/invocation bugs already fixed in ci/e2fsdroid_job.sh (the -e flag, AdServices path
# prefix, ext4 feature negotiation, orphan_file, shared_blocks, -N inode count): those are
# parameter-level issues that apply equally to a prebuilt or freshly-built binary.
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/e2fsdroid_bin_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

log "== build e2fsdroid + mke2fs (LonelyFool/e2fsdroid_and_mke2fs: vendored libbase/libcutils/liblog/libselinux/libcrypto, clang, host x86_64)"
sudo apt-get update -qq
sudo apt-get install -y -qq clang zlib1g-dev android-sdk-libsparse-utils 2>&1 | tail -n 5
for pkg in libsepol-dev libsepol2-dev libsepol1-dev; do
  if sudo apt-get install -y -qq "$pkg" 2>>"$OUT/apt_sepol.txt"; then
    log "installed $pkg (provides sepol.h for libselinux's host build)"
    break
  fi
done
git clone --depth 1 https://github.com/LonelyFool/e2fsdroid_and_mke2fs.git "$W/e2fsdroid_src" > "$OUT/clone.txt" 2>&1
CLONE_RC=$?
log "clone exit=$CLONE_RC"
if [ "$CLONE_RC" -ne 0 ]; then
  log "CLONE FAILED -- see clone.txt. Stopping (build step cannot proceed)."
  cat "$OUT/clone.txt" | tee -a "$OUT/log.txt"
  tar -czf "$HERE/e2fsdroid_bin_out.tar.gz" -C "$HERE" e2fsdroid_bin_out
  exit 1
fi
CLONE_SHA=$(git -C "$W/e2fsdroid_src" rev-parse HEAD)
log "e2fsdroid_and_mke2fs clone HEAD: $CLONE_SHA"
echo "$CLONE_SHA" > "$OUT/source_commit.txt"

# --- 4 real, confirmed build-time bugs/gaps in this third-party build script on x86_64
#     ubuntu-latest (commit 9194f37a's 3 fixes (a)(b)(c) + commit e4f4b643's fix (d)); route
#     around each rather than giving up the whole build, per the owner's original instruction.
# (a) e2fsprogs/lib/ext2fs's own compile line hardcodes an absolute "-I/2/include" (almost
#     certainly a leaked author-local path) instead of the correct repo-relative
#     "../../../include" every OTHER compile line in this same script correctly uses.
sed -i 's#-I/2/include#-I../../../include#' "$W/e2fsdroid_src/make.sh"
# (b) liblog/logger_write.cpp uses std::unique_lock without including <mutex> -- fails on this
#     runner's newer libstdc++ which stopped transitively pulling <mutex> in from other headers.
sed -i '1i #include <mutex>' "$W/e2fsdroid_src/liblog/logger_write.cpp"
# (c) the script's own zlib build step is gated behind `if HOSTTYPE=arm||aarch64` -- skipped on
#     x86_64, yet both final link commands unconditionally reference "zlib/libz.a". Work around
#     by placing the system zlib1g-dev static library at the path the link commands expect.
SYS_LIBZ=$(find /usr/lib /usr/lib/x86_64-linux-gnu -name 'libz.a' 2>/dev/null | head -n1)
if [ -n "$SYS_LIBZ" ]; then
  cp "$SYS_LIBZ" "$W/e2fsdroid_src/zlib/libz.a"
  log "workaround (c): copied system $SYS_LIBZ -> e2fsdroid_src/zlib/libz.a"
else
  log "workaround (c) FAILED: no system libz.a found even after installing zlib1g-dev -- build will likely still fail at the final link step"
fi
# (d) include/cutils/threads.h redeclares "extern pid_t gettid();" without glibc's __THROW
#     (noexcept) specifier -- glibc >= 2.30's own <unistd.h> already declares gettid() with
#     __THROW, so in C++ this vendored re-declaration now conflicts. glibc already provides the
#     real symbol, so just drop the vendored re-declaration.
sed -i 's/extern pid_t gettid();/\/\/ removed: glibc >= 2.30 unistd.h already declares gettid() with __THROW, conflicting otherwise/' \
  "$W/e2fsdroid_src/include/cutils/threads.h"

( cd "$W/e2fsdroid_src" && bash make.sh ) > "$OUT/build.txt" 2>&1
BUILD_RC=$?
log "build.sh exit=$BUILD_RC"
E2FSDROID_BIN="$W/e2fsdroid_src/e2fsprogs/contrib/android/e2fsdroid"
MKE2FS_BIN="$W/e2fsdroid_src/e2fsprogs/misc/mke2fs"
if [ ! -x "$E2FSDROID_BIN" ] || [ ! -x "$MKE2FS_BIN" ]; then
  log "BUILD FAILED: one or both binaries not produced (e2fsdroid present=$([ -x "$E2FSDROID_BIN" ] && echo yes || echo no), mke2fs present=$([ -x "$MKE2FS_BIN" ] && echo yes || echo no))"
  log "-- last 80 lines of build.txt:"
  tail -n 80 "$OUT/build.txt" | tee -a "$OUT/log.txt"
  tar -czf "$HERE/e2fsdroid_bin_out.tar.gz" -C "$HERE" e2fsdroid_bin_out
  exit 1
fi

mkdir -p "$OUT/bin"
cp "$E2FSDROID_BIN" "$OUT/bin/e2fsdroid_built"
cp "$MKE2FS_BIN" "$OUT/bin/mke2fs_built"
chmod +x "$OUT/bin/e2fsdroid_built" "$OUT/bin/mke2fs_built"
log "build OK: $("$OUT/bin/e2fsdroid_built" 2>&1 | head -n1 || true)"
"$OUT/bin/mke2fs_built" -V 2>&1 | tee "$OUT/mke2fs_version.txt"
( cd "$OUT/bin" && sha256sum e2fsdroid_built mke2fs_built | tee "$OUT/sha256.txt" )

cat > "$OUT/PROVENANCE.txt" <<EOF
Built by ci/e2fsdroid_build_job.sh on ubuntu-latest (GitHub Actions) from:
  source: https://github.com/LonelyFool/e2fsdroid_and_mke2fs
  commit: $CLONE_SHA
  vendored e2fsprogs version: $(cat "$OUT/mke2fs_version.txt" 2>/dev/null | head -n1)

4 build-time fixes applied before compiling (all previously discovered + confirmed real, see
analysis/DECISIONS.md commits 9194f37a / e4f4b643):
  (a) fixed a hardcoded "-I/2/include" -> "-I../../../include" in e2fsprogs/lib/ext2fs's compile line
  (b) added a missing "#include <mutex>" to liblog/logger_write.cpp
  (c) copied the system libz.a into zlib/libz.a (script's own arm/aarch64-only zlib build step
      never runs on x86_64, but both link commands unconditionally reference that path)
  (d) dropped cutils/threads.h's gettid() re-declaration (conflicts with glibc >= 2.30's own
      __THROW-qualified declaration)

These are BUILD-TIME fixes only. They do NOT cover the 7 separate RUN-TIME/invocation bugs
documented in analysis/DECISIONS.md (the -e sparse/raw flag, the /system path prefix for
AdServices removal, mke2fs's ext4-profile default feature set, the unrecognized orphan_file
token, shared_blocks missing from mke2fs's own -O allowlist, the missing -N inode count, and
mke2fs/e2fsdroid's real install paths under e2fsprogs/misc and e2fsprogs/contrib/android) --
those remain the caller's responsibility regardless of whether this binary was downloaded
prebuilt or compiled fresh.
EOF
cat "$OUT/PROVENANCE.txt" | tee -a "$OUT/log.txt"

log "== DONE =="
tar -czf "$HERE/e2fsdroid_bin_out.tar.gz" -C "$HERE" e2fsdroid_bin_out
ls -la "$HERE/e2fsdroid_bin_out.tar.gz"
