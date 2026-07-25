/*---------------------------------------------------------------------------*\
  Description
      Implementation of the Kunz cavitation model.

      Sign convention matches v2412 interPhaseChangeFoam Kunz. See header
      for full documentation of the math and F&K variant flags.

\*---------------------------------------------------------------------------*/

#include "Kunz.H"
#include "addToRunTimeSelectionTable.H"
#include "fvc.H"

namespace Foam
{
namespace cavitationModels
{
    defineTypeNameAndDebug(Kunz, 0);
    addToRunTimeSelectionTable(cavitationModel, Kunz, components);
}
}


// * * * * * * * * * * * * * * * * Constructors  * * * * * * * * * * * * * * //

Foam::cavitationModels::Kunz::Kunz
(
    const multiphaseMixtureThermo& mixture,
    const dictionary& dict
)
:
    cavitationModel(typeName, mixture, dict),
    UInf_("UInf", dimVelocity, cavitationModelCoeffs_),
    tInf_("tInf", dimTime, cavitationModelCoeffs_),
    Cc_("Cc", dimless, cavitationModelCoeffs_),
    Cv_("Cv", dimless, cavitationModelCoeffs_),
    p0_(pSat().dimensions(), Zero),
    mcCoeff_("mcCoeff", dimensionSet(1, -3, -1, 0, 0), 0.0),
    mvCoeff_("mvCoeff", dimensionSet(0, -2, 1, 0, 0), 0.0),
    interfaceWeighting_
    (
        cavitationModelCoeffs_.getOrDefault<Switch>("interfaceWeighting", false)
    ),
    alphaInt_
    (
        "alphaInt",
        dimless,
        cavitationModelCoeffs_.getOrDefault<scalar>("alphaInt", 0.1)
    ),
    pressureGating_
    (
        cavitationModelCoeffs_.getOrDefault<Switch>("pressureGating", false)
    )
{
    // Compute combined coefficients using domain-averaged densities.
    // Matches v2412 interPhaseChangeFoam Kunz which uses constant rho1/rho2.
    const scalar rhoVavg =
        vaporPhase().thermo().rho()().weightedAverage(mesh_.V()).value();
    const scalar rhoLavg =
        liquidPhase().thermo().rho()().weightedAverage(mesh_.V()).value();

    mcCoeff_.value() = Cc_.value() * rhoVavg / tInf_.value();
    mvCoeff_.value() =
        Cv_.value() * rhoVavg
      / (0.5 * rhoLavg * sqr(UInf_.value()) * tInf_.value());

    Info<< "Kunz cavitation model: Cv=" << Cv_.value()
        << ", Cc=" << Cc_.value()
        << ", UInf=" << UInf_.value() << " m/s"
        << ", tInf=" << tInf_.value() << " s"
        << ", pSat=" << pSat().value() << " Pa" << endl;

    if (interfaceWeighting_)
    {
        Info<< "  Fuchs & Koch interface weighting ENABLED, alphaInt="
            << alphaInt_.value() << endl;
    }
    if (pressureGating_)
    {
        Info<< "  Fuchs & Koch pressure gating ENABLED (0.001 floor)" << endl;
    }
}


// * * * * * * * * * * * * * Private member functions * * * * * * * * * * * //

Foam::tmp<Foam::volScalarField>
Foam::cavitationModels::Kunz::condensationWeight
(
    const volScalarField& alphaLiq
) const
{
    if (interfaceWeighting_)
    {
        return sqr(max(alphaLiq - alphaInt_, dimensionedScalar("zero", dimless, 0.0)));
    }
    else
    {
        return sqr(alphaLiq);
    }
}


// * * * * * * * * * * * * * * Member Functions * * * * * * * * * * * * * * //

Foam::Pair<Foam::tmp<Foam::volScalarField>>
Foam::cavitationModels::Kunz::mDotAlphal() const
{
    const volScalarField& p =
        mesh_.lookupObject<volScalarField>("p");

    const volScalarField& alphaLiq = liquidPhase();
    volScalarField limitedAlphaLiq(clamp(alphaLiq, zero_one{}));

    const dimensionedScalar pFloor
    (
        "pFloor",
        pSat().dimensions(),
        gateFloor() * pSat().value()
    );

    return Pair<tmp<volScalarField>>
    (
        // Condensation coefficient (multiplies (1 - alpha_l))
        mcCoeff_ * condensationWeight(limitedAlphaLiq)
       * max(p - pSat(), p0_) / max(p - pSat(), pFloor),

        // Vaporisation coefficient (multiplies alpha_l)
        mvCoeff_ * min(p - pSat(), p0_)
    );
}


Foam::Pair<Foam::tmp<Foam::volScalarField>>
Foam::cavitationModels::Kunz::mDotP() const
{
    const volScalarField& p =
        mesh_.lookupObject<volScalarField>("p");

    const volScalarField& alphaLiq = liquidPhase();
    volScalarField limitedAlphaLiq(clamp(alphaLiq, zero_one{}));

    const dimensionedScalar pFloor
    (
        "pFloor",
        pSat().dimensions(),
        gateFloor() * pSat().value()
    );

    return Pair<tmp<volScalarField>>
    (
        // Condensation coeff (multiplies (p - pSat))
        -(mcCoeff_ * condensationWeight(limitedAlphaLiq) * (1.0 - limitedAlphaLiq)
       * pos0(p - pSat()) / max(p - pSat(), pFloor)),

        // Vaporisation coeff (multiplies (p - pSat); negative sign so
        // negative * negative = positive vaporisation rate when p < pSat)
        mvCoeff_ * limitedAlphaLiq * neg(p - pSat())
    );
}


bool Foam::cavitationModels::Kunz::read()
{
    cavitationModelCoeffs_.readEntry("UInf", UInf_);
    cavitationModelCoeffs_.readEntry("tInf", tInf_);
    cavitationModelCoeffs_.readEntry("Cc", Cc_);
    cavitationModelCoeffs_.readEntry("Cv", Cv_);

    interfaceWeighting_ =
        cavitationModelCoeffs_.getOrDefault<Switch>("interfaceWeighting", false);
    pressureGating_ =
        cavitationModelCoeffs_.getOrDefault<Switch>("pressureGating", false);
    if (interfaceWeighting_)
    {
        alphaInt_.value() =
            cavitationModelCoeffs_.getOrDefault<scalar>("alphaInt", 0.1);
    }

    // Recompute combined coefficients
    const scalar rhoVavg =
        vaporPhase().thermo().rho()().weightedAverage(mesh_.V()).value();
    const scalar rhoLavg =
        liquidPhase().thermo().rho()().weightedAverage(mesh_.V()).value();

    mcCoeff_.value() = Cc_.value() * rhoVavg / tInf_.value();
    mvCoeff_.value() =
        Cv_.value() * rhoVavg
      / (0.5 * rhoLavg * sqr(UInf_.value()) * tInf_.value());

    return true;
}


// ************************************************************************* //
