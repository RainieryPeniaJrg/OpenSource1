/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;
using OpenSource1.Core.ValueObjects;

namespace OpenSource1.SmokeTests.Core.ValueObjects;

public class SectorTests
{
    [Fact]
    public void Constructor_ConNombreValido_NormalizaNombre()
    {
        var sector = Sector.Of(" Zona Norte ");

        Assert.Equal("Zona Norte", sector.Nombre);
    }

    [Fact]
    public void Constructor_ConNombreVacio_LanzaErroresDeDominioConCampoNombre()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(() => Sector.Of("   "));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("sector.nombre_requerido", error.Codigo);
        Assert.Equal("nombre", error.Campo);
    }

    [Fact]
    public void Constructor_ConNombreCampoExplicito_UsaEseNombreEnLugarDelParametro()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(() => Sector.Of("   ", "Sector"));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("Sector", error.Campo);
    }
}
