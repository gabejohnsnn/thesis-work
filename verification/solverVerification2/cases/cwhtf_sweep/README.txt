CWHTF stability-envelope sweep (density ratio x Cc, sharp pocket)
Split workflow: Python on the Mac, solver run in the container (no Python needed there).

FILES
  sweep.py         Mac: --gen (make cases) and --plot (results.csv -> png)
  run.sh           container: runs + harvests every case -> results.csv (pure shell/awk)
  cwhtf_template/  tokenized CWHTF-150601 case

STEPS
  1. Mac:        python3 sweep.py --gen          # creates sweep_cases/
  2. copy in:    docker cp sweep_cases <ID>:/home/openfoam/cases/cwhtf_sweep/
                 docker cp run.sh     <ID>:/home/openfoam/cases/cwhtf_sweep/
  3. container:  (source OpenFOAM + user appbin, then)  cd .../cwhtf_sweep && bash run.sh
  4. copy back:  docker cp <ID>:/home/openfoam/cases/cwhtf_sweep/results.csv .
  5. Mac:        python3 sweep.py --plot         # -> sweep_envelope.png

Grid = RATIOS, CCS at the top of sweep.py. Density ratio set by pocket pressure
(p_pocket = 1.3675e8 / ratio); Cv = Cc. Densify near the survive/abort boundary and repeat.
