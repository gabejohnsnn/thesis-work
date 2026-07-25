#!/bin/sh
# Run the fixed-dt stiffness cases in the container (sourced). Pure shell.
set -u
SOLVER=compressibleMultiphaseInterFoamCavitation
HERE=$(cd "$(dirname "$0")" && pwd)
command -v "$SOLVER" >/dev/null 2>&1 || { echo "source OpenFOAM + user appbin first"; exit 1; }
echo "case,deltaT,outcome,t_abort,minT,pMax" > "$HERE/stiffness_results.csv"
for d in "$HERE"/r3000_Cc1000_*/; do
    name=$(basename "$d"); dt=$(cut -d, -f4 "$d/meta.csv")
    printf '%s (dt=%s) ... ' "$name" "$dt"
    ( cd "$d" && blockMesh >log.blockMesh 2>&1 && rm -rf 0 && cp -r 0.orig 0 \
        && setFields >log.setFields 2>&1 && "$SOLVER" >log.solver 2>&1 )
    log="$d/log.solver"
    lt=$(grep '^Time = ' "$log" | tail -1 | awk '{print $3}')
    minT=$( { grep -oE 'min\(T\)[[:space:]]*=[[:space:]]*-?[0-9.eE+]+' "$log";
              grep -oE 'Negative[^:]*:[[:space:]]*-?[0-9.eE+]+' "$log"; } \
            | grep -oE '\-?[0-9.eE+]+$' | sort -g | head -1 )
    pMax=$( grep -oE 'max\(p\)[[:space:]]*=[[:space:]]*-?[0-9.eE+]+' "$log" \
            | grep -oE '\-?[0-9.eE+]+$' | sort -g | tail -1 )
    if grep -q 'FOAM FATAL' "$log" && grep -qi 'negative.*temperature' "$log"; then
        oc=ABORT_negT; ta=$lt; else
        if grep -qE '^End' "$log"; then oc=survived; ta=; else oc=incomplete; ta=$lt; fi
    fi
    echo "$name,$dt,$oc,$ta,$minT,$pMax" >> "$HERE/stiffness_results.csv"
    printf '%s  t_abort=%s  minT=%s  pMax=%s\n' "$oc" "$ta" "$minT" "$pMax"
done
echo "wrote stiffness_results.csv"
