/*---------------------------------------------------------------------------*\
  Description
      Null cavitation model implementation. Returns zero fields with
      correct dimensions so the pEqn and alphaEqn assemble identically
      to the base solver when this model is active.

\*---------------------------------------------------------------------------*/

#include "noCavitation.H"
#include "addToRunTimeSelectionTable.H"

namespace Foam
{
namespace cavitationModels
{
    defineTypeNameAndDebug(noCavitation, 0);
    addToRunTimeSelectionTable(cavitationModel, noCavitation, components);
}
}


Foam::cavitationModels::noCavitation::noCavitation
(
    const multiphaseMixtureThermo& mixture,
    const dictionary& dict
)
:
    cavitationModel(typeName, mixture, dict)
{
    Info<< "Cavitation DISABLED (noCavitation model)" << endl;
}


Foam::Pair<Foam::tmp<Foam::volScalarField>>
Foam::cavitationModels::noCavitation::mDotAlphal() const
{
    // Returns zero fields with the dimensions of mass per (volume * time).
    // These multiply alpha (dimensionless) in the alpha equation, so the
    // coefficient itself carries [kg/(m^3 s)].
    const dimensionSet rateDims(1, -3, -1, 0, 0);
    const fvMesh& mesh = mesh_;

    return Pair<tmp<volScalarField>>
    (
        volScalarField::New
        (
            "noCavitation_mDotc_alphal",
            mesh,
            dimensionedScalar("zero", rateDims, 0.0)
        ),
        volScalarField::New
        (
            "noCavitation_mDotv_alphal",
            mesh,
            dimensionedScalar("zero", rateDims, 0.0)
        )
    );
}


Foam::Pair<Foam::tmp<Foam::volScalarField>>
Foam::cavitationModels::noCavitation::mDotP() const
{
    // These coefficients multiply (p - pSat) [Pa], so they carry
    // [kg/(m^3 s Pa)] = [s / m^2].
    const dimensionSet rateOverPdims(-1, -2, 1, 0, 0);
    const fvMesh& mesh = mesh_;

    return Pair<tmp<volScalarField>>
    (
        volScalarField::New
        (
            "noCavitation_mDotc_P",
            mesh,
            dimensionedScalar("zero", rateOverPdims, 0.0)
        ),
        volScalarField::New
        (
            "noCavitation_mDotv_P",
            mesh,
            dimensionedScalar("zero", rateOverPdims, 0.0)
        )
    );
}

// ************************************************************************* //
