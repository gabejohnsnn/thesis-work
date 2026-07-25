# Solver verification battery — `compressibleMultiphaseInterFoamCavitation`

A graded set of small, fast, 1D-tube cases for checking that the solver is
implemented correctly and for reproducing the density-ratio instability boundary
as a standalone artifact. Every case is a 1 m × 0.05 m slab, 200×1×1, gravity
off, so `p_rgh == p` and nothing confounds the reading.

## What this can and cannot tell you

The correctness tiers (0–3) are deliberately kept in the **stable density-ratio
regime (~1000:1)**, below the boundary where this solver loses stability
(~6,840:1 onset, ~47,300:1 fatal negative-T abort). That is intentional: if a
correctness tier fails, it is a real implementation bug, not the known
instability masking the signal. Tier 4 is separate — it *characterizes* the
boundary rather than passing a check.

## Tiers

| Tier | Isolates | Pass criterion |
|------|----------|----------------|
| 0 `sanity` | build + field/model construction | runs, fields stay flat, no crash |
| 1 `zeroTransfer` | base VOF with Cv=Cc=0 | acoustic wave arrival ≈ x/c at probes |
| 2 `vaporization` | mDot_v only (Cv on, Cc off) | vapor grows only where p < pSat |
| 3 `condensation` | mDot_c only (Cv off, Cc on) | vapor pocket shrinks |
| 4 `ratioLadder` | density-ratio dependence | divergence onset near documented boundary |

## Run

```bash
bash build.sh          # assembles cases/ from baseCase + variants/
cd cases/tier0_sanity
./Allrun               # blockMesh -> setFields -> solver ; see log.solver
```

In your Docker image, source OpenFOAM + your user appbin first (your `runCav`
wrapper), then invoke `./Allrun` inside the case.

## Physics

Validated `constant/` values are wired into `baseCase/` (water perfectFluid
R=7403/rho0=998 -> c~1473 m/s; vapor perfectGas M=18; Kunz Cv=Cc=100, pSat=2890).
Correctness tiers inherit these unless a tier overrides them for a stated reason:

- Tier 2 substitutes a denser fixed-density vapor (a labeled numerical stand-in)
  so the vaporization branch can be exercised below the instability. Everything
  else uses the validated EOS.
- Tier 4 keeps the validated perfectGas vapor and sets the density ratio via the
  cavity initialization pressure (rho_l/rho_v ~ 1.35e8 / p_pocket), because with
  perfectGas the ratio is pressure-dependent, not a fixed constant. The top rung
  lands at ~pSat, i.e. the real cavitation regime.

Note the physical reality this exposes: real water vapor near pSat sits at
~47,000:1, which is the documented fatal ratio. The vaporization branch therefore
cannot be exercised at true water properties below the instability -- that
coupling is the diagnostic finding, not an artifact of the test setup.

