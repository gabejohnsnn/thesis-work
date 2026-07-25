// =========================================================================
// Construct the cavitation model.
//
// Reads constant/cavitationProperties for the model name and coefficients.
// The 'model' entry selects between Kunz, noCavitation, and any future
// derived classes added to cavitationModels/.
//
// Included from createFields.H after multiphaseMixtureThermo construction.
// =========================================================================

Info<< "Reading cavitationProperties\n" << endl;

IOdictionary cavitationProperties
(
    IOobject
    (
        "cavitationProperties",
        runTime.constant(),
        mesh,
        IOobject::MUST_READ,
        IOobject::NO_WRITE
    )
);

autoPtr<cavitationModel> cavitation =
    cavitationModel::New(mixture, cavitationProperties);
