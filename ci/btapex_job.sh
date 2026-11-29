#!/usr/bin/env bash
# Decompile the system Bluetooth APEX (Bluetooth.apk + service-bluetooth.jar) and search it for any dependency on the Xiaomi
# Bluetooth extension (package com.xiaomi.bluetooth, its permissions, its content providers). Read-only.
# usage: btapex_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/btapex_out"; mkdir -p "$OUT"; LOG="$OUT/log.txt"; : > "$LOG"
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
W="$HOME/work/btapex"; mkdir -p "$W"; sudo mkdir -p /mnt/btapex
find /mnt/lab -type f \( -name '*.apex' -o -name '*.capex' \) 2>/dev/null | grep -iE 'com\.android\.bt|bluetooth|btservices' | sort > "$OUT/apex_candidates.txt"
say "candidates: $(wc -l < "$OUT/apex_candidates.txt")"; cat "$OUT/apex_candidates.txt" | tee -a "$LOG"
f=$(head -n 1 "$OUT/apex_candidates.txt"); [ -n "$f" ] || { say "NO BT APEX FOUND"; exit 1; }
d="$W/x"; rm -rf "$d"; mkdir -p "$d"; cp "$f" "$d/in"; ( cd "$d" && unzip -q -o in 2>/dev/null )
if [ -f "$d/original_apex" ]; then mv "$d/original_apex" "$d/inner.apex"; mkdir -p "$d/inner"; ( cd "$d/inner" && unzip -q -o ../inner.apex ); P="$d/inner/apex_payload.img"; else P="$d/apex_payload.img"; fi
[ -f "$P" ] || { say "NO PAYLOAD"; exit 1; }
if file -b "$P" | grep -q EROFS; then T=erofs; O=loop,ro; else T=ext4; O=loop,ro,noload; fi
sudo mount -t "$T" -o "$O" "$P" /mnt/btapex && say "mounted ($T)" || { say "MOUNT FAILED"; exit 1; }
sudo find /mnt/btapex -type f | sort > "$OUT/payload_files.txt"; wc -l "$OUT/payload_files.txt" | tee -a "$LOG"
export JAVA_OPTS="-Xmx10g"
APK=$(sudo find /mnt/btapex -name 'Bluetooth.apk' | head -n 1); JAR=$(sudo find /mnt/btapex -name 'service-bluetooth.jar' | head -n 1)
say "apk=$APK jar=$JAR"
mkdir -p "$W/src"
[ -n "$APK" ] && timeout 1200 jadx --no-res --threads-count 4 --no-debug-info --show-bad-code --log-level ERROR -d "$W/src/Bluetooth" "$APK" > "$OUT/jadx_apk.log" 2>&1; say "jadx apk rc=$?"
[ -n "$JAR" ] && timeout 900 jadx --no-res --threads-count 4 --no-debug-info --show-bad-code --log-level ERROR -d "$W/src/service-bluetooth" "$JAR" > "$OUT/jadx_jar.log" 2>&1; say "jadx jar rc=$?"
say "java files: $(find "$W/src" -name '*.java' | wc -l)"

say "== search: any reference to the Xiaomi extension, its permissions, providers, actions"
S="$W/src"
grep -rn --include=*.java -E 'com\.xiaomi\.bluetooth|whitelistprovideraccess|miui\.bluetooth|com\.android\.bluetooth\.ble\.(app|whitelist)|headsetdata|content://[a-z.]*bluetooth[a-z./]*(whitelist|ble|headset)|WhiteListProvider|MiuiBle|miui\.permission\.[A-Z_]*BLE|ACCESS_BLE_SETTINGS|BLE_IMMEDIATE_ALERT|MIPUSH_RECEIVE|ADMIN_BLE' "$S" > "$OUT/refs_xiaomi_ext.txt" 2>/dev/null
wc -l "$OUT/refs_xiaomi_ext.txt" | tee -a "$LOG"
say "== search: Xiaomi-specific classes / content providers inside the system Bluetooth itself"
grep -rln --include=*.java -E 'Miui|miui|xiaomi|Xiaomi' "$S/Bluetooth" 2>/dev/null | head -n 80 > "$OUT/xiaomi_files_in_apk.txt"
grep -rn --include=*.java -E '"content://[^"]+"|ContentResolver.*query|getContentResolver\(\)\.(query|call|insert|update)' "$S/Bluetooth" 2>/dev/null | grep -iE 'xiaomi|miui|whitelist|headset|ble' | head -n 60 > "$OUT/provider_calls.txt"
grep -rn --include=*.java -E 'Settings\.(Global|System|Secure)\.(get|put)' "$S/Bluetooth" 2>/dev/null | grep -iE 'miui|xiaomi|mi_|MI_' | head -n 60 > "$OUT/settings_mi_keys.txt"
grep -rn --include=*.java -E 'sendBroadcast.*(xiaomi|miui)|setPackage\("com\.(xiaomi|miui)' "$S/Bluetooth" 2>/dev/null | head -n 40 > "$OUT/broadcasts_to_xiaomi.txt"
grep -rhoE --include=*.java 'https?://[A-Za-z0-9._-]+\.[A-Za-z]{2,}[A-Za-z0-9._~:/?#@!$&()*+,;=%-]{0,80}' "$S" 2>/dev/null | sort | uniq -c | sort -rn | head -n 60 > "$OUT/urls_in_bt_apex.txt"
grep -rn --include=*.java -E 'OneTrack|onetrack|com\.miui\.analytics|MiStat|TRACK_EVENT' "$S" 2>/dev/null | head -n 60 > "$OUT/telemetry_refs.txt"
for f in refs_xiaomi_ext xiaomi_files_in_apk provider_calls settings_mi_keys broadcasts_to_xiaomi telemetry_refs urls_in_bt_apex; do say "$f: $(wc -l < "$OUT/$f.txt") lines"; done
# keep the decompiled sources of every file that matched, plus the small ones, for offline reading
mkdir -p "$OUT/matched"
# second pass: callers of the Xiaomi providers and every class that builds a content:// URI from the Xiaomi authority
grep -rn --include=*.java -E 'SoundBoxClassify|mMiuiBluetoothContentAuthority|MiuiBluetoothContentAuthority|headsetdata|AirpodsModel|feature_all|device_classify' "$S" > "$OUT/refs_second_pass.txt" 2>/dev/null
wc -l "$OUT/refs_second_pass.txt" | tee -a "$LOG"
{ cut -d: -f1 "$OUT/refs_xiaomi_ext.txt"; cut -d: -f1 "$OUT/refs_second_pass.txt"; cut -d: -f1 "$OUT/provider_calls.txt"; find "$S/Bluetooth" -name 'AdapterService.java' -o -name 'SoundBoxClassify.java' -o -name 'MiuiBluetoothContentProvider*.java'; } | sort -u | head -n 300 | while read -r p; do [ -f "$p" ] && cp --parents "$p" "$OUT/matched/" 2>/dev/null; done
say "matched files kept: $(find "$OUT/matched" -type f | wc -l)"
cp "$APK.sha256" "$OUT/" 2>/dev/null; sudo sha256sum "$APK" "$JAR" > "$OUT/sha256.txt" 2>/dev/null
sudo chown -R "$(id -u):$(id -g)" "$OUT" 2>/dev/null
cd "$HERE" && tar -czf btapex_out.tar.gz btapex_out && ls -l btapex_out.tar.gz
