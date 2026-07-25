/*---------------------------------------------------------------------------*\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     |
    \\  /    A nd           | www.openfoam.com
     \\/     M anipulation  |
-------------------------------------------------------------------------------
    Copyright (C) 2019-2021 OpenCFD Ltd.
    Copyright (C) YEAR AUTHOR, AFFILIATION
-------------------------------------------------------------------------------
License
    This file is part of OpenFOAM.

    OpenFOAM is free software: you can redistribute it and/or modify it
    under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    OpenFOAM is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
    FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License
    for more details.

    You should have received a copy of the GNU General Public License
    along with OpenFOAM.  If not, see <http://www.gnu.org/licenses/>.

\*---------------------------------------------------------------------------*/

#include "fixedValueFvPatchFieldTemplate.H"
#include "addToRunTimeSelectionTable.H"
#include "fvPatchFieldMapper.H"
#include "volFields.H"
#include "surfaceFields.H"
#include "unitConversion.H"
#include "PatchFunction1.H"

//{{{ begin codeInclude
#line 29 "/home/openfoam/waterHammerCase_2phase/0/U/boundaryField/inlet"
#include "fvCFD.H"
//}}} end codeInclude


// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

namespace Foam
{

// * * * * * * * * * * * * * * * Local Functions * * * * * * * * * * * * * * //

//{{{ begin localCode

//}}} end localCode


// * * * * * * * * * * * * * * * Global Functions  * * * * * * * * * * * * * //

// dynamicCode:
// SHA1 = 2df1e7466f6df383299e675c56fdff2e204a1bd4
//
// unique function name that can be checked if the correct library version
// has been loaded
extern "C" void valveOrifice_2df1e7466f6df383299e675c56fdff2e204a1bd4(bool load)
{
    if (load)
    {
        // Code that can be explicitly executed after loading
    }
    else
    {
        // Code that can be explicitly executed before unloading
    }
}

// * * * * * * * * * * * * * * Static Data Members * * * * * * * * * * * * * //

makeRemovablePatchTypeField
(
    fvPatchVectorField,
    valveOrificeFixedValueFvPatchVectorField
);

} // End namespace Foam


// * * * * * * * * * * * * * * * * Constructors  * * * * * * * * * * * * * * //

Foam::
valveOrificeFixedValueFvPatchVectorField::
valveOrificeFixedValueFvPatchVectorField
(
    const fvPatch& p,
    const DimensionedField<vector, volMesh>& iF
)
:
    parent_bctype(p, iF)
{
    if (false)
    {
        printMessage("Construct valveOrifice : patch/DimensionedField");
    }
}


Foam::
valveOrificeFixedValueFvPatchVectorField::
valveOrificeFixedValueFvPatchVectorField
(
    const valveOrificeFixedValueFvPatchVectorField& rhs,
    const fvPatch& p,
    const DimensionedField<vector, volMesh>& iF,
    const fvPatchFieldMapper& mapper
)
:
    parent_bctype(rhs, p, iF, mapper)
{
    if (false)
    {
        printMessage("Construct valveOrifice : patch/DimensionedField/mapper");
    }
}


Foam::
valveOrificeFixedValueFvPatchVectorField::
valveOrificeFixedValueFvPatchVectorField
(
    const fvPatch& p,
    const DimensionedField<vector, volMesh>& iF,
    const dictionary& dict
)
:
    parent_bctype(p, iF, dict)
{
    if (false)
    {
        printMessage("Construct valveOrifice : patch/dictionary");
    }
}


Foam::
valveOrificeFixedValueFvPatchVectorField::
valveOrificeFixedValueFvPatchVectorField
(
    const valveOrificeFixedValueFvPatchVectorField& rhs
)
:
    parent_bctype(rhs),
    dictionaryContent(rhs)
{
    if (false)
    {
        printMessage("Copy construct valveOrifice");
    }
}


Foam::
valveOrificeFixedValueFvPatchVectorField::
valveOrificeFixedValueFvPatchVectorField
(
    const valveOrificeFixedValueFvPatchVectorField& rhs,
    const DimensionedField<vector, volMesh>& iF
)
:
    parent_bctype(rhs, iF)
{
    if (false)
    {
        printMessage("Construct valveOrifice : copy/DimensionedField");
    }
}


// * * * * * * * * * * * * * * * * Destructor  * * * * * * * * * * * * * * * //

Foam::
valveOrificeFixedValueFvPatchVectorField::
~valveOrificeFixedValueFvPatchVectorField()
{
    if (false)
    {
        printMessage("Destroy valveOrifice");
    }
}


// * * * * * * * * * * * * * * * Member Functions  * * * * * * * * * * * * * //

void
Foam::
valveOrificeFixedValueFvPatchVectorField::updateCoeffs()
{
    if (this->updated())
    {
        return;
    }

    if (false)
    {
        printMessage("updateCoeffs valveOrifice");
    }

//{{{ begin code
    #line 40 "/home/openfoam/waterHammerCase_2phase/0/U/boundaryField/inlet"
const fvPatch& p = this->patch();
            const scalar t   = this->db().time().value();

            const scalar pTank   = 2.0e6;    // Pa, 20 bar -- GIVEN, not a placeholder
            const scalar rho0    = 998.2;    // kg/m3, must match thermophysicalProperties.water
            const scalar kOpen   = 12.5;     // fully-open loss coefficient
            const scalar tOpen   = 0.006;    // s, 6 ms opening transition
            const scalar fMin    = 0.02;     // lift-fraction floor, avoids 1/f^2 blowup

            scalar f = min(t / tOpen, 1.0);
            f = max(f, fMin);
            const scalar kEff = kOpen / (f * f);

            const volScalarField& pField =
                this->db().lookupObject<volScalarField>("p");
            const fvPatchScalarField& pPatch = pField.boundaryField()[p.index()];

            vectorField& Uf = *this;
            forAll(Uf, facei)
            {
                const scalar pLocal = pPatch[facei];
                const scalar dP = pTank - pLocal;
                scalar V = 0.0;
                if (dP > 0)
                {
                    V = sqrt(2.0 * dP / (rho0 * kEff));
                }
                Uf[facei] = vector(V, 0, 0);
            }
//}}} end code

    this->parent_bctype::updateCoeffs();
}


// ************************************************************************* //

