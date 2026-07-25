CWHTF stability + physicality sweep  (density ratio x Cc, sharp pocket)

MAIN SWEEP  (Python on Mac, solver run in container)
  1. Mac:        python3 sweep.py --gen
  2. copy in:    docker cp sweep_cases <ID>:/home/openfoam/cases/cwhtf_sweep/
                 docker cp run.sh     <ID>:/home/openfoam/cases/cwhtf_sweep/
  3. container:  (source, then)  cd .../cwhtf_sweep && bash run.sh
  4. copy back:  docker cp <ID>:.../cwhtf_sweep/results.csv .
  5. Mac:        python3 sweep.py --plot     # -> sweep_envelope.png
  results.csv now also records pMax and regime=physical/inert/aborted, so the
  survival map distinguishes "survived + collapsed" from "survived but inert".

STIFFNESS TEST  (decides numerical vs intrinsic)
  Cc=1000 at ratio 3000 (mildest driving) with FIXED dt, adaptivity off.
  container:  cd stiffness_test && bash run_stiffness.sh
  -> stiffness_results.csv.  Run dt1e-7 first; if it survives where the adaptive
     run aborted, the negative-T failure is explicit source-stiffness (fixable),
     NOT a density-ratio wall. If both dt cases still abort, it's intrinsic.
