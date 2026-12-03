#!/usr/bin/env bash
# Strings / needed libs / dynamic symbols of selected native files, plus a listing of the 751 bin dirs. usage: binstr_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/binstr_out"; mkdir -p "$OUT/s"
{ for d in system_ext/bin system_ext/xbin system/system/xbin vendor/bin odm/bin product/bin mi_ext/product/bin; do echo "== $d"; sudo ls -la "/mnt/lab/$d" 2>&1 | head -n 400; done; } > "$OUT/bin_dirs_ls.txt"
while IFS= read -r rel; do
  [ -z "$rel" ] && continue
  f="/mnt/lab/$rel"; n=$(echo "$rel" | tr '/' '_')
  if sudo test -e "$f"; then
    { echo "### $rel"; sudo ls -la "$f"; sudo file "$f"; echo "--- NEEDED/SONAME"; sudo readelf -d "$f" 2>/dev/null | grep -E 'NEEDED|SONAME|RUNPATH'; echo "--- imported dynsyms (undefined)"; sudo readelf --dyn-syms -W "$f" 2>/dev/null | awk '$7=="UND"{print $8}' | sort -u | head -n 300; } > "$OUT/s/$n.info.txt" 2>&1
    sudo strings -n 5 "$f" > "$OUT/s/$n.strings.txt" 2>/dev/null
    echo "ok $rel $(wc -l < "$OUT/s/$n.strings.txt") string lines"
  else echo "ABSENT $rel" | tee -a "$OUT/s/_absent.txt"; fi
done < "$HERE/analysis/binstr_list.txt"
# the odex of the htmlviewer: compiled against which dex checksum (is it stale after patching?)
sudo oatdump --oat-file=/mnt/lab/system/system/priv-app/HTMLViewer/oat/arm64/HTMLViewer.odex --header-only > "$OUT/htmlviewer_odex_header.txt" 2>&1 || sudo strings -n 8 /mnt/lab/system/system/priv-app/HTMLViewer/oat/arm64/HTMLViewer.odex | head -n 40 > "$OUT/htmlviewer_odex_header.txt"
sudo chown -R "$(id -u):$(id -g)" "$OUT"
tar -czf "$HERE/binstr_out.tar.gz" -C "$HERE" binstr_out && ls -l "$HERE/binstr_out.tar.gz"
