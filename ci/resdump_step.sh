#!/usr/bin/env bash
# Resource-value dump (runs after jadx_job.sh in the same CI job; firmware still mounted at /mnt/lab).
# For every APK in the list prints the VALUES of selected resource names (aapt2 dump resources) and the <meta-data> of the manifest.
# Reusable: edit analysis/resdump_names.txt (one resource name per line) and analysis/resdump_apks.txt (one /mnt/lab path per line).
set -uo pipefail
HERE="$PWD"; OUT="$HERE/resdump_out"; mkdir -p "$OUT"
AAPT2="$(command -v aapt2 || ls $HOME/lab-bin/aapt2 2>/dev/null | head -n1)"
echo "aapt2: $AAPT2"
NAMES="$(paste -sd'|' "$HERE/analysis/resdump_names.txt")"
while IFS= read -r apk; do
  [ -z "$apk" ] && continue
  for f in /mnt/lab/$apk; do
    [ -f "$f" ] || { echo "MISSING $f" >> "$OUT/_missing.txt"; continue; }
    tag=$(echo "$f" | sed 's#/mnt/lab/##; s#/#_#g')
    "$AAPT2" dump resources "$f" > "$OUT/$tag.res.txt" 2>&1
    "$AAPT2" dump xmltree --file AndroidManifest.xml "$f" > "$OUT/$tag.manifest.txt" 2>&1
    {
      echo "=== $f"; echo "--- package/target"
      grep -E "targetPackage|package=|isStatic|overlay" "$OUT/$tag.manifest.txt" | head -n 6
      echo "--- meta-data"
      grep -E -A2 "E: meta-data" "$OUT/$tag.manifest.txt" | grep -E "name\(|value\(" | head -n 40
      echo "--- values"
      grep -E -A3 "resource .* (bool|integer|string|array)/($NAMES)" "$OUT/$tag.res.txt" | head -n 60
    } >> "$OUT/_hits.txt"
  done
done < "$HERE/analysis/resdump_apks.txt"
echo "--- summary"; grep -c '^===' "$OUT/_hits.txt"
tar -czf "$HERE/resdump_out.tar.gz" -C "$HERE" resdump_out && ls -l "$HERE/resdump_out.tar.gz"
