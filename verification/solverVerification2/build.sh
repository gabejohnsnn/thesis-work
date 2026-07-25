#!/usr/bin/env bash
# Assembles fully runnable OpenFOAM cases under cases/ from baseCase + variant overlays.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="$HERE/baseCase"; V="$HERE/variants"; OUT="$HERE/cases"
rm -rf "$OUT"; mkdir -p "$OUT"

apply_endtime () {  # $1 case dir, $2 frag file (contains "endTime <v>;")
  [ -f "$2" ] || return 0
  local val; val=$(grep -oE 'endTime[[:space:]]+[^;]+;' "$2")
  sed -i "s|^endTime.*|$val|" "$1/system/controlDict"
}
overlay () {  # copy any constant/system/0.orig files present in $1 into case $2
  for sub in constant system 0.orig; do
    [ -d "$1/$sub" ] || continue
    find "$1/$sub" -type f ! -name '*.frag' -exec cp {} "$2/$sub/" \;
  done
}
scaffold () {  # $1 case name  -> returns path
  local c="$OUT/$1"; cp -r "$BASE" "$c"
  cp "$HERE/Allrun.template" "$c/Allrun"; cp "$HERE/Allclean.template" "$c/Allclean"
  chmod +x "$c/Allrun" "$c/Allclean"; echo "$c"
}

# --- tiers 0..3 ---
for t in tier0_sanity tier1_zeroTransfer tier2_vaporization tier3_condensation; do
  c=$(scaffold "$t")
  overlay "$V/$t" "$c"
  apply_endtime "$c" "$V/$t/system/controlDict.frag"
  [ -f "$V/$t/README" ] && cp "$V/$t/README" "$c/README"
  echo "built $t"
done

# --- tier 4 ladder: one case per rung, cavity pressure sets the ratio ---
while IFS=$'\t' read -r name pocketp ratio; do
  [ -z "$name" ] && continue
  c=$(scaffold "tier4_$name")
  cp "$V/tier4_ratioLadder/cavitationProperties" "$c/constant/cavitationProperties"
  sed "s|__POCKETP__|$pocketp|g" "$V/tier4_ratioLadder/setFieldsDict.template" > "$c/system/setFieldsDict"
  sed -i "s|^endTime.*|endTime 1e-3;|" "$c/system/controlDict"
  printf 'RUNG %s  cavity p=%s Pa  initial liquid/vapor ratio ~%s:1\n' "$name" "$pocketp" "$ratio" > "$c/README"
  echo "built tier4_$name (p=$pocketp Pa, ratio ~$ratio:1)"
done < "$V/tier4_ratioLadder/ladder.tsv"

echo; echo "All cases assembled under: $OUT"
