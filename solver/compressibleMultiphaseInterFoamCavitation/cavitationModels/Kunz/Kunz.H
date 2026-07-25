/*---------------------------------------------------------------------------*\
  Class
      Foam::cavitationModels::Kunz

  Description
      Kunz cavitation model for compressibleMultiphaseInterFoamCavitation.

      Default form (matches v2412 interPhaseChangeFoam Kunz):

          mDot_v = Cv * rho_v * alpha_l * min(p - pSat, 0)
                   / [0.5 * rho_l * UInf^2 * tInf]

          mDot_c = Cc * rho_v * alpha_l^2 * H(p - pSat) / tInf

      where H is a smoothed Heaviside step on (p > pSat):
          H = max(p - pSat, 0) / max(p - pSat, 0.01 * pSat)

      This matches the implementation in v2412's interPhaseChangeFoam
      Kunz class, which is itself a hybrid between Kunz et al. (2000)
      and downstream variants (e.g. Yu et al. 2017).

      Optional Fuchs & Koch (2021, ICONE28-61351) variant flags:

        interfaceWeighting=true:
          Replace alpha_l^2 with (alpha_l - alphaInt)^2 in mDot_c, with
          alphaInt a tunable threshold (default 0.1). Activates condensation
          only in cells with substantial liquid content.

        pressureGating=true:
          Tighter floor on the smoothed step:
            H = max(p - pSat, 0) / max(p - pSat, 0.001 * pSat)
          Matches the literal Fuchs & Koch denominator coefficient.

      Default coefficients (Cv = Cc = 100) follow Kunz et al. (2000).
      Fuchs & Koch used 1000; the user should specify in cavitationProperties.

  Reference
      Kunz, R.F., et al., "A preconditioned Navier-Stokes method for
      two-phase flows with application to cavitation prediction,"
      Computers & Fluids 29, 849-875 (2000).

      Fuchs, P., Koch, M.K., "Water hammer simulation in two-phase flow
      regimes using open source code OpenFOAM," Proc. ICONE28,
      ICONE28-61351 (2021).

  SourceFiles
      Kunz.C

\*---------------------------------------------------------------------------*/

#ifndef cavitationModels_Kunz_H
#define cavitationModels_Kunz_H

#include "cavitationModel.H"
#include "Switch.H"

namespace Foam
{
namespace cavitationModels
{

/*---------------------------------------------------------------------------*\
                              Class Kunz Declaration
\*---------------------------------------------------------------------------*/

class Kunz
:
    public cavitationModel
{
    // Private data

        //- Free-stream reference velocity
        dimensionedScalar UInf_;

        //- Mean-flow reference time scale
        dimensionedScalar tInf_;

        //- Condensation coefficient
        dimensionedScalar Cc_;

        //- Vaporisation coefficient
        dimensionedScalar Cv_;

        //- Dimensioned zero used in min/max clipping
        dimensionedScalar p0_;

        //- Combined mDot_c coefficient
        dimensionedScalar mcCoeff_;

        //- Combined mDot_v coefficient
        dimensionedScalar mvCoeff_;


        // Fuchs & Koch (2021) variant flags

        //- If true, use (alpha_l - alphaInt)^2 instead of alpha_l^2
        Switch interfaceWeighting_;

        //- Interface threshold (only used if interfaceWeighting=true)
        dimensionedScalar alphaInt_;

        //- If true, use tighter pressure gate (0.001 vs 0.01)
        Switch pressureGating_;


    // Private member functions

        //- Returns the pressure-gate denominator coefficient (0.01 or 0.001)
        scalar gateFloor() const
        {
            return pressureGating_ ? 0.001 : 0.01;
        }

        //- Returns the cell-by-cell condensation alpha-weighting factor
        //  (alpha_l^2 by default, (alpha_l - alphaInt)^2 with F&K weighting)
        tmp<volScalarField> condensationWeight
        (
            const volScalarField& alphaLiq
        ) const;


public:

    //- Runtime type information
    TypeName("Kunz");


    // Constructors

        //- Construct from components
        Kunz
        (
            const multiphaseMixtureThermo& mixture,
            const dictionary& dict
        );


    //- Destructor
    virtual ~Kunz() = default;


    // Member functions

        //- Mass condensation and vaporisation rate coefficients,
        //  formatted for alpha equation use (Pair: condensation, vaporisation).
        virtual Pair<tmp<volScalarField>> mDotAlphal() const override;

        //- Mass condensation and vaporisation rate coefficients,
        //  formatted as multipliers on (p - pSat).
        virtual Pair<tmp<volScalarField>> mDotP() const override;

        //- Correct the Kunz phaseChange model (currently a no-op,
        //  matching v2412's stateless Kunz)
        virtual void correct() override {}

        //- Re-read the cavitationProperties dictionary
        virtual bool read() override;
};


} // End namespace cavitationModels
} // End namespace Foam

#endif

// ************************************************************************* //
