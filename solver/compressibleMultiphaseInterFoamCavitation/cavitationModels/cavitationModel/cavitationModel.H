/*---------------------------------------------------------------------------*\
  Class
      Foam::cavitationModel

  Description
      Abstract base class for cavitation models in
      compressibleMultiphaseInterFoamCavitation.

      Mirrors the interface of v2412's
      Foam::phaseChangeTwoPhaseMixture from interPhaseChangeFoam, but is
      scoped to the compressible multiphase mixture (water/vapor/air) used
      by compressibleMultiphaseInterFoam. Phase identification is by name
      via cavitationProperties dictionary entries 'liquidPhase' and
      'vaporPhase'; other phases (e.g. non-condensable gas) are ignored
      by the cavitation model.

      Returns mass condensation and vaporisation rate coefficients in the
      same Pair<tmp<volScalarField>> format as v2412 so consumers can
      reuse the implicit/explicit MULES split from interPhaseChangeFoam.

  SourceFiles
      cavitationModel.C
      newCavitationModel.C

\*---------------------------------------------------------------------------*/

#ifndef cavitationModel_H
#define cavitationModel_H

#include "multiphaseMixtureThermo.H"
#include "typeInfo.H"
#include "runTimeSelectionTables.H"
#include "volFields.H"
#include "dimensionedScalar.H"
#include "autoPtr.H"
#include "Pair.H"

namespace Foam
{

/*---------------------------------------------------------------------------*\
                        Class cavitationModel Declaration
\*---------------------------------------------------------------------------*/

class cavitationModel
{
protected:

    // Protected data

        //- Reference to the multiphase mixture
        const multiphaseMixtureThermo& mixture_;
        const fvMesh& mesh_;    
        //- Cavitation model coefficient dictionary (sub-dict of cavitationProperties)
        dictionary cavitationModelCoeffs_;

        //- Name of the liquid phase
        word liquidPhaseName_;

        //- Name of the vapor phase
        word vaporPhaseName_;

        //- Saturation vapour pressure
        dimensionedScalar pSat_;


    // Protected member functions

        //- No copy construct
        cavitationModel(const cavitationModel&) = delete;

        //- No copy assignment
        void operator=(const cavitationModel&) = delete;

public:

    //- Runtime type information
    TypeName("cavitationModel");


    // Declare run-time constructor selection table
        declareRunTimeSelectionTable
        (
            autoPtr,
            cavitationModel,
            components,
            (
                const multiphaseMixtureThermo& mixture,
                const dictionary& dict
            ),
            (mixture, dict)
        );


    // Selectors

        //- Return a reference to the selected cavitation model
        static autoPtr<cavitationModel> New
        (
            const multiphaseMixtureThermo& mixture,
            const dictionary& dict
        );


    // Constructors

        //- Construct from components
        cavitationModel
        (
            const word& type,
            const multiphaseMixtureThermo& mixture,
            const dictionary& dict
        );


    //- Destructor
    virtual ~cavitationModel() = default;


    // Member functions

        //- Return const-access to the saturation vapour pressure
        const dimensionedScalar& pSat() const
        {
            return pSat_;
        }

        //- Name of the liquid phase
        const word& liquidPhaseName() const
        {
            return liquidPhaseName_;
        }

        //- Name of the vapor phase
        const word& vaporPhaseName() const
        {
            return vaporPhaseName_;
        }

        //- Const access to the liquid phase
        const phaseModel& liquidPhase() const
        {
            return mixture_.phases()[liquidPhaseName_];
        }

        //- Const access to the vapor phase
        const phaseModel& vaporPhase() const
        {
            return mixture_.phases()[vaporPhaseName_];
        }

        //- Return the mass condensation and vaporisation rate coefficients.
        //  First entry: coefficient to multiply (1 - alpha_liquid) for condensation rate.
        //  Second entry: coefficient to multiply alpha_liquid for vaporisation rate.
        //  Sign convention matches v2412: condensation coeff is positive when
        //  p > pSat, vaporisation coeff is negative when p < pSat.
        virtual Pair<tmp<volScalarField>> mDotAlphal() const = 0;

        //- Return the mass condensation and vaporisation rate coefficients
        //  to multiply (p - pSat). Same sign convention as mDotAlphal.
        virtual Pair<tmp<volScalarField>> mDotP() const = 0;

        //- Correct the cavitation model (called once per timestep)
        virtual void correct() = 0;

        //- Re-read the cavitationProperties dictionary
        virtual bool read() = 0;
};


} // End namespace Foam

#endif

// ************************************************************************* //
