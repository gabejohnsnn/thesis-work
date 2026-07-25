#!/usr/bin/env python3
"""
sweep.py -- CWHTF stability-envelope sweep: density ratio x condensation coefficient.

Generates a grid of CWHTF-150601 cases (sharp pocket), varying the initial vapor-pocket
pressure (which sets the liquid/vapor density ratio) and the Kunz Cc (=Cv) coefficient
(which sets condensation authority). Runs each, records whether it survives to endTime or
aborts on negative temperature, the time-to-abort, and the minimum T reached. Then plots
a survival map with a min-T panel.

USAGE
  Inside the sourced container (solver on PATH):
      python3 sweep.py --run          # generate + run all cases, write results.csv
  Anywhere with matplotlib (e.g. your Mac base conda env):
      python3 sweep.py --plot         # read results.csv -> sweep_envelope.png
  Both (default); plotting is skipped gracefully if matplotlib is absent:
      python3 sweep.py

Edit GRID below to densify near the transition once you see where it lands.
"""

import os, re, sys, csv, shutil, subprocess

# ----------------------------------------------------------------- GRID (edit me)
# density ratio -> pocket pressure via  rho_l/rho_v ~= 1.3675e8 / p_pocket
# (rho_l=998, vapor perfectGas M=18 at T=296.67 K)
RATIOS = [3000, 6000, 12000, 24000, 36000, 47300]
CCS    = [100, 300, 1000]                 # Cv is set equal to Cc (Fuchs & Koch convention)
ENDTIME = 0.01                            # collapse/abort occurs < 5 ms; 10 ms is ample
RATIO_CONST = 1.3675e8                    # p_pocket = RATIO_CONST / ratio

SOLVER = "compressibleMultiphaseInterFoamCavitation"
HERE   = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "cwhtf_template")
CASES  = os.path.join(HERE, "sweep_cases")
CSV    = os.path.join(HERE, "results.csv")

# ----------------------------------------------------------------- generate + run
def stamp(text, ppocket, cc):
    return (text.replace("__PPOCKET__", f"{ppocket:.1f}")
                .replace("__CV__", str(cc)).replace("__CC__", str(cc))
                .replace("__ENDTIME__", str(ENDTIME)))

def make_case(ratio, cc):
    ppocket = RATIO_CONST / ratio
    name = f"r{ratio}_Cc{cc}"
    dst = os.path.join(CASES, name)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(TEMPLATE, dst)
    for rel in ("system/setFieldsDict", "constant/cavitationProperties", "system/controlDict"):
        p = os.path.join(dst, rel)
        with open(p) as f:
            txt = f.read()
        with open(p, "w") as f:
            f.write(stamp(txt, ppocket, cc))
    # meta line for the shell harvester (run.sh reads this)
    with open(os.path.join(dst, "meta.csv"), "w") as f:
        f.write(f"{ratio},{ppocket:.1f},{cc}\n")
    return name, dst, ppocket

def do_gen():
    os.makedirs(CASES, exist_ok=True)
    n = 0
    for ratio in RATIOS:
        for cc in CCS:
            name, dst, ppocket = make_case(ratio, cc)
            n += 1
            print(f"  generated {name}  (p_pocket={ppocket:.0f} Pa)")
    print(f"[sweep] generated {n} cases under {CASES}")
    print("[sweep] next: copy sweep_cases/ into the container and run  bash run.sh")

def run_case(dst):
    def sh(cmd, logname):
        with open(os.path.join(dst, logname), "w") as log:
            subprocess.run(cmd, cwd=dst, stdout=log, stderr=subprocess.STDOUT, shell=True)
    sh("blockMesh", "log.blockMesh")
    shutil.rmtree(os.path.join(dst, "0"), ignore_errors=True)
    shutil.copytree(os.path.join(dst, "0.orig"), os.path.join(dst, "0"))
    sh("setFields", "log.setFields")
    sh(SOLVER, "log.solver")

def harvest(dst):
    log = os.path.join(dst, "log.solver")
    out = {"outcome": "no-log", "t_abort": "", "minT": "", "last_time": ""}
    if not os.path.exists(log):
        return out
    txt = open(log, errors="ignore").read()
    times = re.findall(r"^Time = ([\d.eE+\-]+)", txt, re.M)
    if times:
        out["last_time"] = times[-1]
    negs = [float(x) for x in re.findall(r"Negative[^:]*temperature[^:]*:\s*([-\d.eE+]+)", txt)]
    minTs = [float(x) for x in re.findall(r"[Mm]in\(T\)\s*=\s*([-\d.eE+]+)", txt)]
    pool = negs + minTs
    if pool:
        out["minT"] = f"{min(pool):.2f}"
    if "FOAM FATAL" in txt and re.search(r"[Nn]egative.*temperature", txt):
        out["outcome"] = "ABORT_negT"
        out["t_abort"] = times[-1] if times else ""
    elif re.search(r"\bEnd\b", txt):
        out["outcome"] = "survived"
    elif "FOAM FATAL" in txt:
        out["outcome"] = "ABORT_other"
        out["t_abort"] = times[-1] if times else ""
    else:
        out["outcome"] = "incomplete"
    return out

def do_run():
    if shutil.which(SOLVER) is None:
        sys.exit(f"[sweep] '{SOLVER}' not on PATH. Source OpenFOAM + your user appbin first.")
    os.makedirs(CASES, exist_ok=True)
    rows = []
    total = len(RATIOS) * len(CCS)
    i = 0
    for ratio in RATIOS:
        for cc in CCS:
            i += 1
            name, dst, ppocket = make_case(ratio, cc)
            print(f"[{i}/{total}] {name}  (p_pocket={ppocket:.0f} Pa) ... ", end="", flush=True)
            run_case(dst)
            h = harvest(dst)
            print(f"{h['outcome']}  t_abort={h['t_abort']}  minT={h['minT']}")
            rows.append({"ratio": ratio, "p_pocket": round(ppocket, 1), "Cc": cc, **h})
    with open(CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ratio", "p_pocket", "Cc", "outcome",
                                          "t_abort", "minT", "last_time"])
        w.writeheader(); w.writerows(rows)
    print(f"\n[sweep] wrote {CSV}")
    return rows

# ----------------------------------------------------------------- plot
def do_plot():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as e:
        print(f"[sweep] matplotlib unavailable ({e}). results.csv is written; "
              f"run  python3 sweep.py --plot  on a machine with matplotlib.")
        return
    if not os.path.exists(CSV):
        sys.exit("[sweep] no results.csv -- run with --run first.")
    rows = list(csv.DictReader(open(CSV)))
    surv = [r for r in rows if r["outcome"] == "survived"]
    fail = [r for r in rows if r["outcome"].startswith("ABORT")]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # panel 1: survival map
    if surv:
        ax1.scatter([float(r["ratio"]) for r in surv], [float(r["Cc"]) for r in surv],
                    marker="o", s=90, facecolors="none", edgecolors="green",
                    linewidths=1.8, label="survived")
    if fail:
        ax1.scatter([float(r["ratio"]) for r in fail], [float(r["Cc"]) for r in fail],
                    marker="x", s=90, c="firebrick", linewidths=2.2, label="abort (neg T)")
    ax1.set_xscale("log"); ax1.set_yscale("log")
    ax1.set_xlabel(r"liquid/vapor density ratio $\rho_\ell/\rho_v$")
    ax1.set_ylabel(r"condensation coefficient $C_c\ (=C_v)$")
    ax1.set_title("Stability envelope"); ax1.grid(True, which="both", alpha=0.3)
    ax1.legend(loc="best")

    # panel 2: min-T reached (continuous proxy for proximity to failure)
    xs, ys, cs = [], [], []
    for r in rows:
        if r["minT"] not in ("", None):
            xs.append(float(r["ratio"])); ys.append(float(r["Cc"])); cs.append(float(r["minT"]))
    if cs:
        sc = ax2.scatter(xs, ys, c=cs, s=120, cmap="coolwarm_r", edgecolors="k", linewidths=0.5)
        cb = fig.colorbar(sc, ax=ax2); cb.set_label("min T reached [K]")
        ax2.axhline(0, color="none")
    ax2.set_xscale("log"); ax2.set_yscale("log")
    ax2.set_xlabel(r"$\rho_\ell/\rho_v$"); ax2.set_ylabel(r"$C_c$")
    ax2.set_title("Minimum temperature before outcome")
    ax2.grid(True, which="both", alpha=0.3)

    fig.tight_layout()
    out = os.path.join(HERE, "sweep_envelope.png")
    fig.savefig(out, dpi=150)
    print(f"[sweep] wrote {out}")

# ----------------------------------------------------------------- main
if __name__ == "__main__":
    args = set(sys.argv[1:])
    if "--gen" in args:
        do_gen()
    elif "--plot" in args and "--run" not in args:
        do_plot()
    elif "--run" in args and "--plot" not in args:
        do_run()
    else:
        do_run(); do_plot()
