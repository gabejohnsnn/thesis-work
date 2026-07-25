#!/bin/sh
# run.sh -- run every generated sweep case and harvest outcomes. Pure POSIX shell + awk.
# Run INSIDE the sourced container (solver on PATH), from the cwhtf_sweep folder:
#     bash run.sh
# Produces results.csv, which you copy back to the Mac for  python3 sweep.py --plot
set -u

SOLVER=compressibleMultiphaseInterFoamCavitation
HERE=$(cd "$(dirname "$0")" && pwd)
CASES="$HERE/sweep_cases"
OUT="$HERE/results.csv"

command -v "$SOLVER" >/dev/null 2>&1 || {
    echo "[run.sh] '$SOLVER' not on PATH -- source OpenFOAM + your user appbin first."; exit 1; }
[ -d "$CASES" ] || { echo "[run.sh] no sweep_cases/ -- run 'python3 sweep.py --gen' on the Mac first."; exit 1; }

echo "ratio,p_pocket,Cc,outcome,t_abort,minT,last_time,pMax,regime" > "$OUT"

for d in "$CASES"/*/; do
    [ -d "$d" ] || continue
    name=$(basename "$d")
    printf '%s ... ' "$name"

    ( cd "$d" || exit 1
      blockMesh > log.blockMesh 2>&1
      rm -rf 0 && cp -r 0.orig 0
      setFields > log.setFields 2>&1
      "$SOLVER" > log.solver 2>&1 )

    log="$d/log.solver"
    meta=$(cat "$d/meta.csv" 2>/dev/null)          # ratio,p_pocket,Cc

    last_time=$(grep '^Time = ' "$log" 2>/dev/null | tail -1 | awk '{print $3}')

    # minimum T seen: from "min(T) = X" and "Negative ... temperature ...: X"
    minT=$( { grep -oE 'min\(T\)[[:space:]]*=[[:space:]]*-?[0-9.eE+]+' "$log" 2>/dev/null \
                | grep -oE '\-?[0-9.eE+]+$';
              grep -oE 'Negative[^:]*temperature[^:]*:[[:space:]]*-?[0-9.eE+]+' "$log" 2>/dev/null \
                | grep -oE '\-?[0-9.eE+]+$'; } | sort -g | head -1 )

    # peak domain pressure over the run (physicality proxy: real collapse -> MPa spike)
    pMax=$( grep -oE 'max\(p\)[[:space:]]*=[[:space:]]*-?[0-9.eE+]+' "$log" 2>/dev/null \
                | grep -oE '\-?[0-9.eE+]+$' | sort -g | tail -1 )

    if grep -q 'FOAM FATAL' "$log" 2>/dev/null && grep -qi 'negative.*temperature' "$log" 2>/dev/null; then
        outcome=ABORT_negT; t_abort=$last_time
    elif grep -qE '^End' "$log" 2>/dev/null; then
        outcome=survived; t_abort=
    elif grep -q 'FOAM FATAL' "$log" 2>/dev/null; then
        outcome=ABORT_other; t_abort=$last_time
    else
        outcome=incomplete; t_abort=
    fi

    # regime tag for survivors: physical if a real (>3 bar) spike occurred, else inert
    if [ "$outcome" = survived ]; then
        regime=$(awk -v p="$pMax" 'BEGIN{ if(p=="") print "unknown";
                 else if (p+0 > 300000) print "physical"; else print "inert" }')
    else
        regime=aborted
    fi

    echo "$meta,$outcome,$t_abort,$minT,$last_time,$pMax,$regime" >> "$OUT"
    printf '%s  t_abort=%s  minT=%s  pMax=%s  %s\n' "$outcome" "$t_abort" "$minT" "$pMax" "$regime"
done

echo "[run.sh] wrote $OUT  -- copy it to the Mac and run: python3 sweep.py --plot"
