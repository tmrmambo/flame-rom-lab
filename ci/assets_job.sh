#!/usr/bin/env bash
# Extract the BUNDLED performance / thermal policy files that are not in the analysis bundle:
#  - APK assets / res/xml / res/raw of Joyose, PowerKeeper, MiuiDaemon, MiSightService (text-like files only, size capped)
#  - odm / vendor / system_ext / product config files that V13 found listed but missing (thermal*, powerhint*, perfboosts*, perfconfigstore*, msm_irqbalance*, joyose*, default_cloud*, miuibooster*, framepredict*)
# Read-only analysis.  usage: assets_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/assets_out"; mkdir -p "$OUT/apk" "$OUT/files"
LOG="$OUT/log.txt"; : > "$LOG"
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }

say "== 1. APK assets"
for spec in "mi_ext|/product/app/Joyose/Joyose.apk|joyose" "system_ext|/app/PowerKeeper/PowerKeeper.apk|powerkeeper" "system_ext|/app/MiuiDaemon/MiuiDaemon.apk|daemon" "system_ext|/app/MiSightService/MiSightService.apk|misight"; do
  IFS='|' read -r part path tag <<< "$spec"
  f="/mnt/lab/$part$path"
  if [ ! -f "$f" ]; then say "MISSING $f"; continue; fi
  d="$OUT/apk/$tag"; mkdir -p "$d"
  unzip -l "$f" > "$d/_listing.txt" 2>&1
  # all entries under assets/, res/xml/, res/raw/ that are not images/fonts/media; unzip keeps the path
  unzip -o -q "$f" 'assets/*' 'res/xml/*' 'res/raw/*' -d "$d/x" 2>>"$LOG" || true
  find "$d/x" -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.webp' -o -iname '*.ttf' -o -iname '*.otf' -o -iname '*.mp3' -o -iname '*.mp4' -o -iname '*.ogg' -o -iname '*.wav' -o -iname '*.gif' -o -iname '*.so' -o -iname '*.dex' \) -delete 2>/dev/null
  find "$d/x" -type f -size +6M -delete 2>/dev/null
  say "$tag: $(find "$d/x" -type f 2>/dev/null | wc -l) files kept ($(du -sh "$d/x" 2>/dev/null | cut -f1))"
  # res/xml in an APK is binary XML: decode what we can with aapt2 if present
  if command -v aapt2 >/dev/null 2>&1; then aapt2 dump xmltree --file res/xml "$f" > "$d/_aapt2_xmltree_probe.txt" 2>&1 || true; fi
done

say "== 2. device props that choose the model / SoC asset folders"
{ echo "# build props"; for p in product system_ext odm vendor system; do for b in /mnt/lab/$p/etc/build.prop /mnt/lab/$p/build.prop /mnt/lab/$p/system/build.prop; do [ -f "$b" ] && grep -HE 'ro.product.(real_)?model|ro.product.device|ro.product.name|mod_device|ro.soc|ro.board.platform|ro.miui.build.region|computility|cpulevel|gpulevel|mms.cache' "$b"; done; done; } > "$OUT/props.txt" 2>&1

say "== 3. perf / thermal / cloud-policy config files in the partitions"
PAT='thermal|powerhint|perfboost|perfconfigstore|perf_pkgconfig|msm_irqbalance|joyose|default_cloud|miuibooster|framepredict|powerkeeper|migt|mcd_|whetstone|cpuset|fps|refresh|dynamic_refresh|game|booster|schedboost|cpufreq|ddr'
for p in system_ext product mi_ext odm vendor system; do
  base="/mnt/lab/$p"; [ -d "$base" ] || continue
  sudo find "$base" -type f \( -path '*/etc/*' -o -path '*/etc' \) 2>/dev/null | grep -iE "$PAT" | grep -viE '\.(png|jpg|ogg|mp3|ttf|so|odex|vdex|art|oat|apk|jar|fsv_meta|prof)$' | head -n 400 > "$OUT/_list_$p.txt"
  n=0
  while read -r f; do
    sz=$(stat -c %s "$f" 2>/dev/null || echo 0); [ "$sz" -gt 3000000 ] && continue
    rel="${f#/mnt/lab/}"; mkdir -p "$OUT/files/$(dirname "$rel")"; sudo cp "$f" "$OUT/files/$rel" 2>/dev/null && n=$((n+1))
  done < "$OUT/_list_$p.txt"
  say "$p: listed $(wc -l < "$OUT/_list_$p.txt"), copied $n"
done
sudo chown -R "$(id -u):$(id -g)" "$OUT" 2>/dev/null
# 4. text-ify binary XML for quick reading where possible (not fatal)
say "== 4. sizes"; du -sh "$OUT" | tee -a "$LOG"; find "$OUT" -type f | wc -l | tee -a "$LOG"
cd "$HERE" && tar -czf assets_out.tar.gz assets_out && ls -l assets_out.tar.gz
