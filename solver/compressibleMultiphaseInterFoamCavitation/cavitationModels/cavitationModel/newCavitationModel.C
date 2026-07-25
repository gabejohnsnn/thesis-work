/*---------------------------------------------------------------------------*\
  Description
      RunTimeSelection factory for cavitationModel. Constructs the model
      named in the 'model' entry of the supplied dictionary. Mirrors the
      pattern used by v2412's phaseChangeTwoPhaseMixtureNew.C.

\*---------------------------------------------------------------------------*/

#include "cavitationModel.H"


Foam::autoPtr<Foam::cavitationModel> Foam::cavitationModel::New
(
    const multiphaseMixtureThermo& mixture,
    const dictionary& dict
)
{
    const word modelType(dict.get<word>("model"));

    Info<< "Selecting cavitation model: " << modelType << endl;

    auto* ctorPtr = componentsConstructorTable(modelType);

    if (!ctorPtr)
    {
        FatalIOErrorInLookup
        (
            dict,
            "cavitationModel",
            modelType,
            *componentsConstructorTablePtr_
        ) << exit(FatalIOError);
    }

    return autoPtr<cavitationModel>(ctorPtr(mixture, dict));
}


// ************************************************************************* //
