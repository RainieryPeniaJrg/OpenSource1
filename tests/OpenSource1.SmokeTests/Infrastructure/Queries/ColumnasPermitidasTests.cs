/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Infrastructure.Data.Queries;

namespace OpenSource1.SmokeTests.Infrastructure.Queries;

public class ColumnasPermitidasTests
{
    private static readonly ColumnasPermitidas Permitidas = new("Nombre", "Email");

    [Fact]
    public void EsValida_DistingueColumnasConocidas()
    {
        Assert.True(Permitidas.EsValida("Nombre"));
        Assert.False(Permitidas.EsValida("Contrasena"));
    }

    [Fact]
    public void Citar_DevuelveLaColumnaEntreComillas()
    {
        Assert.Equal("\"Nombre\"", Permitidas.Citar("Nombre"));
    }

    [Fact]
    public void Citar_EscapaComillasInternasDuplicandolas()
    {
        var permitidas = new ColumnasPermitidas("Nombre\"Raro");

        Assert.Equal("\"Nombre\"\"Raro\"", permitidas.Citar("Nombre\"Raro"));
    }

    [Theory]
    [InlineData("Nombre\"; DROP TABLE \"SociosNegocio")]
    [InlineData("1=1")]
    [InlineData("")]
    public void Citar_RechazaColumnasNoPermitidas(string columna)
    {
        Assert.Throws<ArgumentException>(() => Permitidas.Citar(columna));
    }
}
