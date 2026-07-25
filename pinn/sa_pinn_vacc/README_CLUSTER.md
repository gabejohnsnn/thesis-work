# Running the SA-PINN single-phase baseline on the VACC

Everything here targets the VACC's `nvgpu` partition (NVIDIA GPUs, 48h max,
no memory limit), with `gpu-debug` (2x A100, <=3h) for a quick smoke test.
The `general` partition has no GPUs, so don't use it for this.

Files in this bundle:
- `sa_pinn.py`            SA-PINN training script (env-configurable, checkpoints)
- `network.py`           MLP backbone imported by sa_pinn.py
- `Case_MOC_SFM/`        train.mat / test.mat (3 sensor locations, held-out test at x=50,200)
- `submit_sa_pinn.slurm` full production job (nvgpu, 200k epochs)
- `smoke_sa_pinn.slurm`  20-min GPU smoke test (gpu-debug)

--------------------------------------------------------------------
## 1. Get the files onto the cluster

From your laptop, copy the bundle to the login node you already use
(replace the host with your usual VACC login host):

    scp sa_pinn_vacc.tar.gz <netid>@<vacc-login-host>:~/

Then on the cluster:

    ssh <netid>@<vacc-login-host>
    mkdir -p ~/wh_pinn && tar -xzf ~/sa_pinn_vacc.tar.gz -C ~/wh_pinn
    cd ~/wh_pinn

(If you'd rather keep it on scratch for I/O, untar under your
`/gpfs*/scratch/<netid>/` space instead and submit from there.)

--------------------------------------------------------------------
## 2. Build the Python venv ONCE (on the login node)

The login node has internet; compute nodes may not, so install here.
The pip `torch` wheel bundles its own CUDA runtime, so you do NOT need a
separate cuda module — just a base Python.

    module purge
    module load python3.11          # or: module spider python  to see versions
    python -m venv ~/pinn-venv
    source ~/pinn-venv/bin/activate
    pip install --upgrade pip
    pip install torch scipy numpy matplotlib openpyxl

Sanity-check that torch sees a GPU is done inside the job (login nodes
have no GPU, so `cuda avail` will read False here — that's expected).

Note: the VACC is migrating Anaconda -> Miniforge. The venv approach above
sidesteps that entirely. If you prefer conda, `module load miniforge` and
`conda create -n pinn python=3.11 ...`, then swap the `source .../activate`
line in the .slurm files for `conda activate pinn`.

--------------------------------------------------------------------
## 3. Smoke test on the GPU (optional but recommended)

Confirms it runs on an actual GPU and the loss descends, in ~a minute of
compute:

    sbatch smoke_sa_pinn.slurm
    squeue --me                     # watch it schedule/run
    tail -f sa_pinn_smoke_*.out     # watch the loss column drop

You want to see `cuda avail True`, a GPU name printed, and the middle
(data-loss) column falling steadily. Ctrl-C just stops the tail, not the job.

--------------------------------------------------------------------
## 4. Full production run

    sbatch submit_sa_pinn.slurm

Defaults inside the script: TOTAL_EPOCH=200000, LBFGS_ITER=20000,
CKPT_EVERY=20000. To change the budget without editing the file:

    sbatch --export=ALL,TOTAL_EPOCH=100000,LBFGS_ITER=10000 submit_sa_pinn.slurm

Monitor:

    squeue --me
    tail -f sa_pinn_wh_<jobid>.out
    ls -lt checkpoints/             # a .pt lands every 20k epochs

Each `[ckpt]` line prints epoch, relative L2, and predicted H/V std. The
std values are the thing to watch: on the collapsed solution they sit near
0; as the net develops real spatial structure they should climb toward the
true values (H std ~24.2, V std ~0.284). Rising std = it's working.

--------------------------------------------------------------------
## 5. What you get back

In the job directory after completion:
- `sa.pth`               trained model weights
- `train_loss.npy`, `test_loss.npy`, `lambda_values.npy`   curves for Ch.4
- `loss_train.png`, `loss_test.png`                        quick-look plots
- `checkpoints/ckpt_*.pt`   periodic snapshots (each has model, lamda, wf, L2, stds)

The final stdout block reports the relative L2 at the held-out locations
(x = 50, 200 m) plus final pred-vs-true std. Pull results back with:

    scp -r <netid>@<vacc-login-host>:~/wh_pinn/'sa.pth *.npy *.png checkpoints' ./

--------------------------------------------------------------------
## 6. Interpreting success

This is your working single-phase CONTROL case. Success looks like:
- pred std approaching true std (structure, not a flat mean field), and
- relative L2 dropping well below the ~0.4-0.6 seen at low budget.

Once this converges, the story is clean: the same SA-PINN machinery
reproduces single-phase water hammer at held-out sensor locations, and
breaks down specifically at the sharp two-phase front in your extended
solver. That turns the negative result into a controlled comparison.

## Gotchas already found (see DIAGNOSIS.md)
- Do NOT rescale V by 100 in this SA formulation; it collapses the net to
  the mean. V stays unscaled here.
- Plain `moc_train.py` (non-adaptive) gets stuck at the trivial mean
  minimum on this problem; that's why we use the SA variant.
