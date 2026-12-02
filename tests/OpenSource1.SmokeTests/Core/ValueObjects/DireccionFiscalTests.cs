/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;
using OpenSource1.Core.ValueObjects;

namespace OpenSource1.SmokeTests.Core.ValueObjects;

public class DireccionFiscalTests
{
    [Fact]
    public void Constructor_ConLinea1Valida_NormalizaLineas()
    {
        var direccion = DireccionFiscal.Of(" Calle 1 ", " Apto 2 ");

        Assert.Equal("Calle 1", direccion.Linea1);
        Assert.Equal("Apto 2", direccion.Linea2);
    }

    [Fact]
    public void Constructor_ConLinea1Vacia_LanzaErroresDeDominioConCampoLinea1()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(() => DireccionFiscal.Of("   ", null));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("direccion.linea1_requerida", error.Codigo);
        Assert.Equal("linea1", error.Campo);
    }

    [Fact]
    public void Constructor_ConNombreCampoExplicito_UsaEseNombreEnLugarDelParametro()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(
            () => DireccionFiscal.Of("   ", null, "DireccionLinea1"));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("DireccionLinea1", error.Campo);
    }
}
