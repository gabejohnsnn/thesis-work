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

## Before trusting the physics: swap in three files

The **schema** in `constant/` is authoritative. The **physics constants** are
placeholders. Replace these from your validated Fuchs & Koch case so the numbers
mean something:

1. `constant/thermophysicalProperties.water` — your calibrated liquid EOS (the
   `perfectFluid` values here are a stand-in tuned only to give c ≈ 1480 m/s).
2. `constant/thermophysicalProperties.vapor` — your vapor EOS. **Note:** Tier 4
   overwrites `rho0` on purpose; leave that mechanism alone if you keep the ladder.
3. `constant/cavitationProperties` — confirm `Cv`, `Cc`, `pSat`, `UInf`, `tInf`
   match your calibrated closure. The keyword structure (`model Kunz` +
   `KunzCoeffs {}` + `interfaceWeighting`/`pressureGating`) is already correct.

If you copy the whole validated `constant/` in, only `cavitationProperties`,
`setFieldsDict`, and (Tier 4) vapor `rho0` need to vary per case.
