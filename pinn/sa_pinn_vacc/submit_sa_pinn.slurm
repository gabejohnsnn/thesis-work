#!/bin/bash
#--------- Slurm preamble ---------------------------------------------
#SBATCH --job-name=sa_pinn_wh
#SBATCH --partition=nvgpu            # VACC NVIDIA GPU partition (48h max, no mem limit)
#SBATCH --gres=gpu:1                 # one GPU is plenty for an 8x20 net
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00              # generous; the run is usually far shorter
#SBATCH --output=%x_%j.out           # stdout+stderr -> sa_pinn_wh_<jobid>.out
#SBATCH --mail-type=END,FAIL
##SBATCH --mail-user=gabe.johnson@uvm.edu   # <-- uncomment + set to get email
#--------- End preamble; commands below -------------------------------

set -euo pipefail
echo "Job $SLURM_JOB_ID on $(hostname)  |  $(date)"
cd "$SLURM_SUBMIT_DIR"

# --- environment ------------------------------------------------------
# Build the venv ONCE on the login node first (see README_CLUSTER.md).
# It carries its own CUDA runtime via the pip torch wheel, so no cuda module needed.
module purge
module load miniforge/25.11.0-py3.12   # provides python; must match the module used to build the venv
source "$HOME/pinn-venv/bin/activate"

python -c "import torch; print('torch', torch.__version__, '| cuda avail', torch.cuda.is_available())"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || true

# --- run --------------------------------------------------------------
# Full production budget. Adjust if you want a shorter first pass.
export TOTAL_EPOCH=200000
export LBFGS_ITER=20000
export CKPT_EVERY=20000              # checkpoints/ gets a .pt every 20k epochs

srun python -u sa_pinn.py

echo "Done  |  $(date)"
