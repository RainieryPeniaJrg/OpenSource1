/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;
using OpenSource1.Core.ValueObjects;

namespace OpenSource1.SmokeTests.Core.ValueObjects;

/// <summary>
/// Cubre la validación de datos de entrada de <see cref="Usuario"/>. La normalización de
/// valores válidos y la igualdad ya están cubiertas por
/// <c>OpenSource1.SmokeTests.UsuarioAndApplicationRolesTests</c> (UnitTest1.cs).
/// </summary>
public class UsuarioValidationTests
{
    [Fact]
    public void Constructor_ConUserNameVacio_LanzaErroresDeDominioConCampoUserName()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("   ", "user@mail.com", "Nombre Completo"));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("usuario.username_requerido", error.Codigo);
        Assert.Equal("userName", error.Campo);
    }

    [Fact]
    public void Constructor_ConEmailVacio_LanzaErroresDeDominioConCampoEmail()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("rainiery", "   ", "Nombre Completo"));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("usuario.email_requerido", error.Codigo);
        Assert.Equal("email", error.Campo);
    }

    [Fact]
    public void Constructor_ConFullNameVacio_LanzaErroresDeDominioConCampoFullName()
    {
        var excepcion = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("rainiery", "user@mail.com", "   "));

        var error = Assert.Single(excepcion.Errores);
        Assert.Equal("usuario.nombre_completo_requerido", error.Codigo);
        Assert.Equal("fullName", error.Campo);
    }

    [Fact]
    public void Constructor_ConNombresDeCampoExplicitos_UsanEsosNombresEnLugarDeLosParametros()
    {
        var excepcionUserName = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("   ", "user@mail.com", "Nombre Completo", "UserName", "Email", "FullName"));
        Assert.Equal("UserName", Assert.Single(excepcionUserName.Errores).Campo);

        var excepcionEmail = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("rainiery", "   ", "Nombre Completo", "UserName", "Email", "FullName"));
        Assert.Equal("Email", Assert.Single(excepcionEmail.Errores).Campo);

        var excepcionFullName = Assert.Throws<ErroresDeDominioException>(
            () => Usuario.Of("rainiery", "user@mail.com", "   ", "UserName", "Email", "FullName"));
        Assert.Equal("FullName", Assert.Single(excepcionFullName.Errores).Campo);
    }
}
