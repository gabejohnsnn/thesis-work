/*---------------------------------------------------------------------------*\
  Class
      Foam::cavitationModel

  Description
      Implementation of cavitationModel base class. Constructor reads
      phase names and saturation pressure from the dictionary. Per-model
      coefficients are read by derived classes from a sub-dictionary
      named "{type}Coeffs".

\*---------------------------------------------------------------------------*/

#include "cavitationModel.H"

namespace Foam
{
    defineTypeNameAndDebug(cavitationModel, 0);
    defineRunTimeSelectionTable(cavitationModel, components);
}


// * * * * * * * * * * * * * * * * Constructors  * * * * * * * * * * * * * * //

Foam::cavitationModel::cavitationModel
(
    const word& type,
    const multiphaseMixtureThermo& mixture,
    const dictionary& dict
)
:
    mixture_(mixture),
    mesh_(mixture.T().mesh()),
    cavitationModelCoeffs_(dict.optionalSubDict(type + "Coeffs")),
    liquidPhaseName_(dict.get<word>("liquidPhase")),
    vaporPhaseName_(dict.get<word>("vaporPhase")),
    pSat_("pSat", dimPressure, dict)
{
    // Sanity check: phases exist in the mixture
    if (!mixture_.phases().found(liquidPhaseName_))
    {
        FatalErrorInFunction
            << "Liquid phase '" << liquidPhaseName_
            << "' not found in mixture. Available phases: "
            << mixture_.phases().toc()
            << exit(FatalError);
    }

    if (!mixture_.phases().found(vaporPhaseName_))
    {
        FatalErrorInFunction
            << "Vapor phase '" << vaporPhaseName_
            << "' not found in mixture. Available phases: "
            << mixture_.phases().toc()
            << exit(FatalError);
    }
}

// ************************************************************************* //
