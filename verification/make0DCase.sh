#!/bin/bash
# Generate both kunz0D verification cases.
# Cases differ only in the prescribed pressure value.
#
# Usage: ./make0DCase.sh CASE_NAME P_VALUE ALPHA_V_INITIAL
#
# Example:
#   ./make0DCase.sh kunz0D_condensation  28900  0.5
#   ./make0DCase.sh kunz0D_vaporization  1445   1e-6

set -e

CASE=$1
P=$2
ALPHA_V0=$3

if [ -z "$CASE" ] || [ -z "$P" ] || [ -z "$ALPHA_V0" ]; then
    echo "Usage: $0 CASE_NAME P_VALUE ALPHA_V_INITIAL"
    exit 1
fi

# Compute alpha_l initial (alpha_g = 0)
ALPHA_L0=$(python3 -c "print(1.0 - $ALPHA_V0)")

mkdir -p "$CASE"/{0,constant,system}

# -------------------- system/blockMeshDict --------------------
cat > "$CASE/system/blockMeshDict" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }

scale 1;

vertices
(
    (0 0 0) (1 0 0) (1 1 0) (0 1 0)
    (0 0 0.1) (1 0 0.1) (1 1 0.1) (0 1 0.1)
);

blocks ( hex (0 1 2 3 4 5 6 7) (1 1 1) simpleGrading (1 1 1) );

edges ();

boundary
(
    xLeft   { type patch; faces ((0 4 7 3)); }
    xRight  { type patch; faces ((1 2 6 5)); }
    yBottom { type patch; faces ((0 1 5 4)); }
    yTop    { type patch; faces ((3 7 6 2)); }
    zFront  { type empty; faces ((0 3 2 1)); }
    zBack   { type empty; faces ((4 5 6 7)); }
);
EOF

# -------------------- system/controlDict --------------------
cat > "$CASE/system/controlDict" <<EOF
FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }

application     compressibleMultiphaseInterFoamCavitation;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         0.05;
deltaT          1e-5;
writeControl    adjustableRunTime;
writeInterval   1e-4;
purgeWrite      0;
writeFormat     ascii;
writePrecision  10;
writeCompression off;
timeFormat      general;
timePrecision   8;
runTimeModifiable true;

adjustTimeStep  no;
maxCo           0.5;
maxAlphaCo      0.5;
maxDeltaT       1;
EOF

# -------------------- system/fvSchemes --------------------
cat > "$CASE/system/fvSchemes" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object fvSchemes; }

ddtSchemes      { default Euler; }
gradSchemes     { default Gauss linear; }
divSchemes
{
    default                         none;
    "div\(rhoPhi,U\)"               Gauss limitedLinearV 1;
    "div\(phi,alpha.*\)"            Gauss vanLeer;
    "div\(phirb,alpha.*\)"          Gauss linear;
    "div\(phi,.*\)"                 Gauss upwind;
    div((muEff*dev2(T(grad(U)))))   Gauss linear;
    div(rhoPhi,T)                   Gauss upwind;
    div(rhoPhi,K)                   Gauss linear;
    div(phi,p)                      Gauss upwind;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes   { default corrected; }
EOF

# -------------------- system/fvSolution --------------------
cat > "$CASE/system/fvSolution" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object fvSolution; }

solvers
{
    "alpha.*"
    {
        nAlphaCorr      1;
        nAlphaSubCycles 1;
        cAlpha          1;
        MULESCorr       no;
        nLimiterIter    3;
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-8;
        relTol          0;
    }
    "(p|p_rgh)"
    {
        solver          PCG;
        preconditioner  DIC;
        tolerance       1e-7;
        relTol          0.01;
    }
    "(p|p_rgh)Final"
    {
        $p_rgh;
        relTol          0;
    }
    "(U|T|k|epsilon).*"
    {
        solver          PBiCGStab;
        preconditioner  DILU;
        tolerance       1e-7;
        relTol          0;
    }
}

PIMPLE
{
    momentumPredictor   yes;
    nOuterCorrectors    1;
    nCorrectors         3;
    nNonOrthogonalCorrectors 0;
    pRefCell            0;
    pRefValue           0;
}
EOF

# -------------------- constant/g --------------------
cat > "$CASE/constant/g" <<'EOF'
FoamFile { version 2.0; format ascii; class uniformDimensionedVectorField; object g; }
dimensions [0 1 -2 0 0 0 0];
value (0 0 0);
EOF

# -------------------- constant/turbulenceProperties --------------------
cat > "$CASE/constant/turbulenceProperties" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object turbulenceProperties; }
simulationType laminar;
EOF

# -------------------- constant/thermophysicalProperties (master) --------------------
cat > "$CASE/constant/thermophysicalProperties" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object thermophysicalProperties; }

phases (water vapor air);

pMin pMin [1 -1 -2 0 0] 100;

sigmas
(
    (water vapor)   0
    (water air)     0
    (vapor air)     0
);
EOF

# -------------------- per-phase thermo --------------------
# Water: perfectFluid with R chosen so psi = 1/(RT) gives c ~= 1483 m/s
# at T=297K. R = 1/(psi*T) = 1/(4.55e-7 * 297) = 7403 J/(kg K).
cat > "$CASE/constant/thermophysicalProperties.water" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object thermophysicalProperties.water; }
thermoType
{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          hConst;
    equationOfState perfectFluid;
    specie          specie;
    energy          sensibleInternalEnergy;
}
mixture
{
    specie      { molWeight 18.0; }
    equationOfState
    {
        R       7403;
        rho0    998;
    }
    thermodynamics { Cp 4180; Hf 0; }
    transport      { mu 1e-3; Pr 7.0; }
}
EOF

cat > "$CASE/constant/thermophysicalProperties.vapor" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object thermophysicalProperties.vapor; }
thermoType
{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          hConst;
    equationOfState perfectGas;
    specie          specie;
    energy          sensibleInternalEnergy;
}
mixture
{
    specie         { molWeight 18.0; }
    thermodynamics { Cp 2000; Hf 0; }
    transport      { mu 1e-5; Pr 1.0; }
}
EOF

cat > "$CASE/constant/thermophysicalProperties.air" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object thermophysicalProperties.air; }
thermoType
{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          hConst;
    equationOfState perfectGas;
    specie          specie;
    energy          sensibleInternalEnergy;
}
mixture
{
    specie         { molWeight 28.96; }
    thermodynamics { Cp 1007; Hf 0; }
    transport      { mu 1.8e-5; Pr 0.7; }
}
EOF

# -------------------- constant/cavitationProperties --------------------
cat > "$CASE/constant/cavitationProperties" <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object cavitationProperties; }

model           Kunz;
liquidPhase     water;
vaporPhase      vapor;
pSat            pSat [1 -1 -2 0 0] 2890;

KunzCoeffs
{
    Cv          100;
    Cc          100;
    UInf        UInf [0 1 -1 0 0] 10;
    tInf        tInf [0 0 1 0 0] 1e-3;
    interfaceWeighting  false;
    pressureGating      false;
}
EOF

# -------------------- 0/p --------------------
cat > "$CASE/0/p" <<EOF
FoamFile { version 2.0; format ascii; class volScalarField; object p; }
dimensions [1 -1 -2 0 0];
internalField uniform $P;
boundaryField
{
    xLeft   { type fixedValue; value uniform $P; }
    xRight  { type fixedValue; value uniform $P; }
    yBottom { type fixedValue; value uniform $P; }
    yTop    { type fixedValue; value uniform $P; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/p_rgh --------------------
cat > "$CASE/0/p_rgh" <<EOF
FoamFile { version 2.0; format ascii; class volScalarField; object p_rgh; }
dimensions [1 -1 -2 0 0];
internalField uniform $P;
boundaryField
{
    xLeft   { type fixedValue; value uniform $P; }
    xRight  { type fixedValue; value uniform $P; }
    yBottom { type fixedValue; value uniform $P; }
    yTop    { type fixedValue; value uniform $P; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/U --------------------
cat > "$CASE/0/U" <<'EOF'
FoamFile { version 2.0; format ascii; class volVectorField; object U; }
dimensions [0 1 -1 0 0];
internalField uniform (0 0 0);
boundaryField
{
    xLeft   { type fixedValue; value uniform (0 0 0); }
    xRight  { type fixedValue; value uniform (0 0 0); }
    yBottom { type fixedValue; value uniform (0 0 0); }
    yTop    { type fixedValue; value uniform (0 0 0); }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/T --------------------
cat > "$CASE/0/T" <<'EOF'
FoamFile { version 2.0; format ascii; class volScalarField; object T; }
dimensions [0 0 0 1 0];
internalField uniform 297;
boundaryField
{
    xLeft   { type fixedValue; value uniform 297; }
    xRight  { type fixedValue; value uniform 297; }
    yBottom { type fixedValue; value uniform 297; }
    yTop    { type fixedValue; value uniform 297; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/alpha.water --------------------
cat > "$CASE/0/alpha.water" <<EOF
FoamFile { version 2.0; format ascii; class volScalarField; object alpha.water; }
dimensions [0 0 0 0 0];
internalField uniform $ALPHA_L0;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/alpha.vapor --------------------
cat > "$CASE/0/alpha.vapor" <<EOF
FoamFile { version 2.0; format ascii; class volScalarField; object alpha.vapor; }
dimensions [0 0 0 0 0];
internalField uniform $ALPHA_V0;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/alpha.air --------------------
cat > "$CASE/0/alpha.air" <<'EOF'
FoamFile { version 2.0; format ascii; class volScalarField; object alpha.air; }
dimensions [0 0 0 0 0];
internalField uniform 0;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- 0/rho.water --------------------
cat > "$CASE/0/rho.water" <<'EOF'
FoamFile { version 2.0; format ascii; class volScalarField; object rho.water; }
dimensions [1 -3 0 0 0];
internalField uniform 998;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

cat > "$CASE/0/rho.vapor" <<'EOF'
FoamFile { version 2.0; format ascii; class volScalarField; object rho.vapor; }
dimensions [1 -3 0 0 0];
internalField uniform 0.021;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

cat > "$CASE/0/rho.air" <<'EOF'
FoamFile { version 2.0; format ascii; class volScalarField; object rho.air; }
dimensions [1 -3 0 0 0];
internalField uniform 1.2;
boundaryField
{
    xLeft   { type zeroGradient; }
    xRight  { type zeroGradient; }
    yBottom { type zeroGradient; }
    yTop    { type zeroGradient; }
    zFront  { type empty; }
    zBack   { type empty; }
}
EOF

# -------------------- Allrun --------------------
cat > "$CASE/Allrun" <<'EOF'
#!/bin/bash
cd "${0%/*}" || exit
blockMesh > log.blockMesh 2>&1
compressibleMultiphaseInterFoamCavitation > log.solver 2>&1
echo "Done. Check log.solver and run plot_results.py for verification."
EOF
chmod +x "$CASE/Allrun"

# -------------------- Allclean --------------------
cat > "$CASE/Allclean" <<'EOF'
#!/bin/bash
cd "${0%/*}" || exit
rm -rf 0.* [1-9]* processor* log.* postProcessing constant/polyMesh
EOF
chmod +x "$CASE/Allclean"

echo "Case $CASE created."
