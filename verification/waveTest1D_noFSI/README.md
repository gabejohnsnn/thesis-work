# waveTest1D — Liquid Acoustic Wave Propagation Test

Phase 1 verification case for `compressibleMultiphaseInterFoamCavitation`.

## Purpose

Verify that the linearized liquid EOS in `thermophysicalProperties.water`
produces pressure waves at the expected acoustic speed:

    a = 1 / sqrt(psi)

If this case gives the correct wave speed, the EOS is wired correctly into
the solver's pressure equation and Phase 1 is complete.

## Setup

- Geometry: 10 m straight pipe, modeled as a 2D planar slab (1 cell thick
            in y and z, with empty patches on those faces). For Phase 1
            wave-propagation testing this is equivalent to a wedge and
            avoids axisymmetric mesh geometry headaches. Switch to a
            wedge mesh in later phases if radial variation matters.
- Mesh: 1000 cells axial, 1 cell y, 1 cell z
- Initial: pure water at p = 1e5 Pa, U = 0
- Boundary: step pressure pulse at inlet (1e5 -> 2e5 Pa at t = 0),
            closed wall at outlet
- Probes at x = 0.1 m, 5.0 m, 9.0 m

## Expected results

The water phase uses the `perfectFluid` EOS:  rho = rho0 + p/(R*T).
At constant T = 297 K, this is equivalent to a linear barotropic EOS
with psi = 1/(R*T) and wave speed a = sqrt(R*T).

For R = 7403 J/(kg K), T = 297 K  (pure water, no FSI):
    a = sqrt(7403 * 297) = 1483 m/s
    Wave arrives at x=5  at t = 3.37 ms
    Wave arrives at x=9  at t = 6.07 ms
    Transit time 5 -> 9: 2.70 ms

For R = 5769 J/(kg K) (Korteweg-corrected, D=0.108, e=0.004, steel):
    a_eff = sqrt(5769 * 297) = 1309 m/s
    Wave arrives at x=5  at t = 3.82 ms
    Wave arrives at x=9  at t = 6.87 ms
    Transit time 5 -> 9: 3.06 ms

Pass criterion: measured transit time within 2% of analytical.

## How to run

    ./Allclean
    ./Allrun

Post-process:

    python ../../scripts/extractWaveSpeed.py postProcessing/probes/0/p

## Notes

- Time step is 1.5 us, acoustic CFL ~ 0.22. Do not increase above 3 us
  without re-verifying wave-front sharpness.
- The vapor and air phases are present in the case (required by
  compressibleMultiphaseInterFoam) but alpha is zero everywhere. They
  exist only to satisfy the solver's expectation of three phases.
- If the wave arrives instantaneously, the psi*dp/dt term is missing
  from the pressure equation - check that hePsiThermo is being used
  and not hRhoThermo.
