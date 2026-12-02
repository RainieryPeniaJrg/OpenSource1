/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Security;
using OpenSource1.Core.ValueObjects;

namespace OpenSource1.SmokeTests;

public class UsuarioAndApplicationRolesTests
{
    [Fact]
    public void Usuario_Constructor_NormalizesValues()
    {
        var usuario = Usuario.Of("  rainiery  ", " USER@MAIL.COM ", "  Rainiery Penia  ");

        Assert.Equal("rainiery", usuario.UserName);
        Assert.Equal("user@mail.com", usuario.Email);
        Assert.Equal("Rainiery Penia", usuario.FullName);
    }

    [Fact]
    public void Usuario_Equality_IsCaseInsensitiveForUserName()
    {
        var first = Usuario.Of("rainiery", "user@mail.com", "Rainiery Penia");
        var second = Usuario.Of("RAINIERY", "user@mail.com", "Rainiery Penia");

        Assert.Equal(first, second);
    }

    [Fact]
    // Legacy: public void ApplicationRoles_All_ContainsThreeExpectedRoles()
    public void ApplicationRoles_All_ContainsLegacyRolesAndVendedor()
    {
        // Legacy: Assert.Equal(3, ApplicationRoles.All.Length);
        Assert.Equal(4, ApplicationRoles.All.Length);
        Assert.Contains(ApplicationRoles.Administrator, ApplicationRoles.All);
        Assert.Contains(ApplicationRoles.Supervisor, ApplicationRoles.All);
        Assert.Contains(ApplicationRoles.Executor, ApplicationRoles.All);
        Assert.Contains(ApplicationRoles.Salesperson, ApplicationRoles.All);
    }
}
