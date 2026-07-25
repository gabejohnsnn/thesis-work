/*---------------------------------------------------------------------------*\
  Class
      Foam::cavitationModels::noCavitation

  Description
      Null cavitation model. Returns zero mass transfer rates. Used to
      verify that the solver reproduces the base (non-cavitating)
      compressibleMultiphaseInterFoam behavior when cavitation is disabled.

      Selected by 'model noCavitation;' in cavitationProperties.

\*---------------------------------------------------------------------------*/

#ifndef cavitationModels_noCavitation_H
#define cavitationModels_noCavitation_H

#include "cavitationModel.H"

namespace Foam
{
namespace cavitationModels
{

class noCavitation
:
    public cavitationModel
{
public:

    TypeName("noCavitation");

    noCavitation
    (
        const multiphaseMixtureThermo& mixture,
        const dictionary& dict
    );

    virtual ~noCavitation() = default;

    virtual Pair<tmp<volScalarField>> mDotAlphal() const override;
    virtual Pair<tmp<volScalarField>> mDotP() const override;
    virtual void correct() override {}
    virtual bool read() override { return true; }
};

} // End namespace cavitationModels
} // End namespace Foam

#endif

// ************************************************************************* //
