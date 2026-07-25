#!/bin/bash
#SBATCH --job-name=wh_2phase
#SBATCH --partition=general
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=48:00:00
#SBATCH --output=log.slurm_%j

set -euo pipefail

module load apptainer
export SIF=/gpfs1/home/g/j/gjohns17/microfluidica_openfoam_2412.sif
FOAM_SOURCE="source /usr/lib/openfoam/openfoam2412/etc/bashrc"

rm -rf 0 processor*
cp -r 0.orig 0

apptainer exec -e "$SIF" bash -c "$FOAM_SOURCE && blockMesh" > log.blockMesh 2>&1

apptainer exec -e "$SIF" bash -c "$FOAM_SOURCE && checkMesh" > log.checkMesh 2>&1 || true
N_FAIL=$(grep -oP 'Failed \K[0-9]+(?= mesh checks)' log.checkMesh || echo 0)
if [[ "$N_FAIL" -gt 2 ]]; then
    echo "checkMesh failed $N_FAIL checks (expected <=2 for wedge axis) -- aborting" >&2
    exit 1
fi

apptainer exec -e "$SIF" bash -c "$FOAM_SOURCE && decomposePar" > log.decomposePar 2>&1

# mpirun now runs INSIDE the container (its own bundled MPI, not the host's) --
# avoids the host/container MPI ABI mismatch that caused
# "attempt to run parallel on 1 processor" when host mpirun wrapped apptainer exec.
apptainer exec -e "$SIF" bash -c "$FOAM_SOURCE && mpirun -np 4 compressibleInterFoam -parallel" > log.run 2>&1

apptainer exec -e "$SIF" bash -c "$FOAM_SOURCE && reconstructPar" > log.reconstructPar 2>&1

echo "Finished"