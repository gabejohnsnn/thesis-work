#!/bin/bash
#SBATCH --job-name=sa_pinn_smoke
#SBATCH --partition=gpu-debug        # A100 debug queue: <=3h, 1 GPU, <=4 CPU, <=75G
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.out

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
module purge
source "$HOME/pinn-venv/bin/activate"
python -c "import torch; print('cuda avail', torch.cuda.is_available())"

# tiny budget just to confirm it runs on the GPU and the loss descends
export TOTAL_EPOCH=5000
export LBFGS_ITER=500
export CKPT_EVERY=0                   # no checkpoints for the smoke test
srun python -u sa_pinn.py
