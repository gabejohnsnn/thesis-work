#!/usr/bin/env python3
"""
Compare numerical alpha.vapor from a kunz0D OpenFOAM run against the
analytical Kunz ODE solution.

Usage:
    python plot_results.py CASE_DIR

Reads:
    CASE_DIR/<time>/alpha.vapor  (internalField uniform value)
    CASE_DIR/constant/cavitationProperties  (Cv, Cc, tInf, UInf, pSat)
    CASE_DIR/0/p  (prescribed pressure)

Outputs:
    alpha_v_comparison.png  with numerical, analytical, error
    Reports L2 error.
"""
import os
import re
import sys
import glob
import numpy as np
from scipy.optimize import brentq

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False


def parse_uniform(filepath, fieldname):
    """Extract 'internalField uniform VALUE;' scalar from an OpenFOAM file."""
    with open(filepath) as f:
        text = f.read()
    m = re.search(r"internalField\s+uniform\s+([0-9eE.+\-]+)\s*;", text)
    if not m:
        raise ValueError(f"No 'internalField uniform' in {filepath}")
    return float(m.group(1))


def parse_coefficient(filepath, key):
    """Find 'key value' or 'key  name [dims] value;' in a dict file."""
    with open(filepath) as f:
        text = f.read()
    # Match dimensioned form: key name [dims] value;
    m = re.search(rf"{key}\s+\S+\s+\[[^\]]+\]\s+([0-9eE.+\-]+)\s*;", text)
    if m:
        return float(m.group(1))
    # Match plain form: key value;
    m = re.search(rf"\b{key}\s+([0-9eE.+\-]+)\s*;", text)
    if m:
        return float(m.group(1))
    raise ValueError(f"No '{key}' in {filepath}")


def read_case(case_dir):
    """Collect all time directories and read alpha.vapor uniform value."""
    times = []
    alphas = []
    # find numeric subdirs
    for d in sorted(os.listdir(case_dir), key=lambda s: float(s) if re.match(r"^[0-9.eE+\-]+$", s) else -1):
        if not re.match(r"^[0-9.eE+\-]+$", d):
            continue
        t = float(d)
        af = os.path.join(case_dir, d, "alpha.vapor")
        if not os.path.exists(af):
            continue
        try:
            alpha_v = parse_uniform(af, "alpha.vapor")
            times.append(t)
            alphas.append(alpha_v)
        except (ValueError, OSError):
            pass
    return np.array(times), np.array(alphas)


def analytical_condensation(t, alpha_v0, Cc, tInf):
    """Implicit Kunz condensation: solve for alpha_v(t) via Brent."""
    def F(av, ti):
        return (np.log(av/(1.0-av)) + 1.0/(1.0-av)
                - np.log(alpha_v0/(1.0-alpha_v0)) - 1.0/(1.0-alpha_v0)
                + Cc*ti/tInf)
    out = np.zeros_like(t)
    for i, ti in enumerate(t):
        if ti == 0.0:
            out[i] = alpha_v0
            continue
        try:
            out[i] = brentq(F, 1e-12, 1.0-1e-12, args=(ti,))
        except ValueError:
            out[i] = np.nan
    return out


def analytical_vaporization(t, alpha_v0, Cv, tInf, p, pSat, rho_l, UInf):
    """Linear ODE: alpha_v(t) = 1 - (1 - alpha_v0) * exp(-beta * t)."""
    beta = -Cv * (p - pSat) / (0.5 * rho_l * UInf**2 * tInf)
    return 1.0 - (1.0 - alpha_v0) * np.exp(-beta * t)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    case_dir = sys.argv[1].rstrip("/")
    case_name = os.path.basename(case_dir)

    # Read coefficients
    cav_props = os.path.join(case_dir, "constant", "cavitationProperties")
    Cv = parse_coefficient(cav_props, "Cv")
    Cc = parse_coefficient(cav_props, "Cc")
    tInf = parse_coefficient(cav_props, "tInf")
    UInf = parse_coefficient(cav_props, "UInf")
    pSat = parse_coefficient(cav_props, "pSat")

    p = parse_uniform(os.path.join(case_dir, "0", "p"), "p")
    alpha_v0 = parse_uniform(os.path.join(case_dir, "0", "alpha.vapor"),
                             "alpha.vapor")
    rho_l = parse_uniform(os.path.join(case_dir, "0", "rho.water"),
                          "rho.water")

    print(f"Case:         {case_name}")
    print(f"p:            {p} Pa")
    print(f"pSat:         {pSat} Pa")
    print(f"alpha_v(0):   {alpha_v0}")
    print(f"Cv, Cc:       {Cv}, {Cc}")
    print(f"tInf, UInf:   {tInf}, {UInf}")
    print(f"rho_l:        {rho_l} kg/m^3")

    # Read numerical
    t, av_num = read_case(case_dir)
    print(f"\n{len(t)} time samples from {t[0]} to {t[-1]} s")

    # Analytical
    if p > pSat:
        av_ana = analytical_condensation(t, alpha_v0, Cc, tInf)
        regime = "condensation"
    else:
        av_ana = analytical_vaporization(t, alpha_v0, Cv, tInf, p, pSat,
                                          rho_l, UInf)
        regime = "vaporization"
    print(f"Regime: {regime}")

    # L2 error
    mask = ~np.isnan(av_ana)
    if mask.sum() < 2:
        print("Too few valid analytical points; cannot compute L2 error.")
        sys.exit(1)
    diff = av_num[mask] - av_ana[mask]
    L2 = np.sqrt(np.trapz(diff**2, t[mask]) / (t[mask][-1] - t[mask][0]))
    L2_rel = L2 / np.sqrt(np.trapz(av_ana[mask]**2, t[mask])
                          / (t[mask][-1] - t[mask][0]))
    print(f"\nL2 error (absolute): {L2:.4e}")
    print(f"L2 error (relative): {L2_rel*100:.3f}%")
    if L2_rel < 0.01:
        print("PASS (< 1% relative L2 error)")
    else:
        print("FAIL")

    if HAS_MPL:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8), sharex=True)
        ax1.plot(t, av_num, "o-", label="Numerical (solver)", markersize=4)
        ax1.plot(t[mask], av_ana[mask], "k--", label="Analytical (Kunz ODE)")
        ax1.set_ylabel(r"$\alpha_v$")
        ax1.set_title(f"{case_name}: {regime}, p = {p} Pa, pSat = {pSat} Pa")
        ax1.legend()
        ax1.grid(True)

        ax2.semilogy(t[mask], np.abs(diff), "r-")
        ax2.set_xlabel("Time [s]")
        ax2.set_ylabel(r"$|\alpha_v^{num} - \alpha_v^{ana}|$")
        ax2.grid(True)

        plt.tight_layout()
        out = os.path.join(case_dir, "alpha_v_comparison.png")
        plt.savefig(out, dpi=120)
        print(f"\nPlot: {out}")


if __name__ == "__main__":
    main()
