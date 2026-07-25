#!/usr/bin/env python3
"""
extractWaveSpeed.py - parse OpenFOAM probe pressure data, find the
wave arrival time at each probe, and compute the measured wave speed.

Usage:
    python extractWaveSpeed.py postProcessing/probes/0/p

Assumes probes were configured in the order: near-inlet, mid-pipe, near-outlet,
matching the waveTest1D case. Adapt PROBE_POSITIONS if you change probes.
"""

import sys
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# Match the controlDict probeLocations order
PROBE_POSITIONS = [5.0, 9.0, 0.1]   # x-coordinates in meters
                                     # Order MUST match controlDict probeLocations
PRESSURE_BASE = 1.0e5                # initial pressure
PRESSURE_STEP = 2.0e5                # imposed inlet step
ARRIVAL_FRACTION = 0.50              # wave "arrives" at 50% of step amplitude
                                     # (50% gives wave-packet centroid, less
                                     # biased by smearing than 10% threshold)


def load_probe_file(path):
    """Read an OF probe output file. Returns t, p_array (shape: [nt, nprobes])."""
    with open(path, "r") as f:
        lines = f.readlines()

    # OF probe files have header lines starting with '#'. Skip them.
    data_lines = [ln for ln in lines if not ln.strip().startswith("#") and ln.strip()]
    data = np.array([[float(x) for x in ln.split()] for ln in data_lines])

    t = data[:, 0]
    p = data[:, 1:]
    return t, p


def find_arrival_time(t, p, p_base, p_step, frac):
    """Find first time when p exceeds p_base + frac*(p_step - p_base)."""
    threshold = p_base + frac * (p_step - p_base)
    above = np.where(p >= threshold)[0]
    if len(above) == 0:
        return None
    idx = above[0]
    if idx == 0:
        return t[0]
    # Linear interpolation between idx-1 and idx for sub-step resolution
    t0, t1 = t[idx - 1], t[idx]
    p0, p1 = p[idx - 1], p[idx]
    return t0 + (threshold - p0) * (t1 - t0) / (p1 - p0)


def main():
    if len(sys.argv) < 2:
        print("Usage: python extractWaveSpeed.py <probe_file>")
        sys.exit(1)

    path = Path(sys.argv[1])
    t, p = load_probe_file(path)
    nprobes = p.shape[1]

    print(f"Loaded {len(t)} time samples for {nprobes} probes")
    print(f"Time range: {t[0]*1000:.3f} ms to {t[-1]*1000:.3f} ms")
    print()

    arrivals = []
    for i in range(nprobes):
        t_arr = find_arrival_time(t, p[:, i], PRESSURE_BASE, PRESSURE_STEP,
                                  ARRIVAL_FRACTION)
        x = PROBE_POSITIONS[i] if i < len(PROBE_POSITIONS) else None
        arrivals.append(t_arr)
        if t_arr is not None and x is not None:
            print(f"Probe {i} (x = {x:5.2f} m): wave arrived at "
                  f"t = {t_arr*1000:7.4f} ms")
        else:
            print(f"Probe {i}: no clear arrival detected")

    print()

    # Compute wave speed from probe pairs
    print("Measured wave speeds:")
    for i in range(len(arrivals) - 1):
        for j in range(i + 1, len(arrivals)):
            if arrivals[i] is None or arrivals[j] is None:
                continue
            dx = PROBE_POSITIONS[j] - PROBE_POSITIONS[i]
            dt = arrivals[j] - arrivals[i]
            if dt <= 0:
                continue
            a = dx / dt
            print(f"  Probes {i}->{j}: dx = {dx:.2f} m, dt = {dt*1000:.4f} ms, "
                  f"a = {a:.1f} m/s")

    print()
    print("Expected (no FSI):  1483 m/s")
    print("Expected (w/ FSI):  1309 m/s")

    # Plot
    fig, ax = plt.subplots(figsize=(10, 6))
    for i in range(nprobes):
        x = PROBE_POSITIONS[i] if i < len(PROBE_POSITIONS) else i
        ax.plot(t * 1000, p[:, i] / 1e5, label=f"x = {x:.2f} m")
        if arrivals[i] is not None:
            ax.axvline(arrivals[i] * 1000, color="gray", linestyle=":", alpha=0.5)

    ax.set_xlabel("Time [ms]")
    ax.set_ylabel("Pressure [bar]")
    ax.set_title("Pressure wave propagation")
    ax.legend()
    ax.grid(True, alpha=0.3)

    outpath = path.parent / "wave_arrival.png"
    fig.savefig(outpath, dpi=120, bbox_inches="tight")
    print(f"\nPlot saved to {outpath}")


if __name__ == "__main__":
    main()
