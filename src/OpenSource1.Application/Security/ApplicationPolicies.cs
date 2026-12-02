/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Security;

public static class ApplicationPolicies
{
    public const string CanAdd = "CanAdd";
    public const string CanModify = "CanModify";
    public const string CanDelete = "CanDelete";
    public const string CanConsult = "CanConsult";
    // Invoice-scoped policies preserve legacy coarse grants without granting global writes to Vendedor.
    public const string CanCapturarFactura = "CanCapturarFactura";
    public const string CanEmitirFactura = "CanEmitirFactura";

    /// <summary>
    /// Configuración reservada al Administrador (Task 8.5: fechas de registro permitidas). En la API exige el rol
    /// <see cref="ApplicationRoles.Administrator"/>; en el token se emite como permiso coarse solo para ese rol (ver
    /// <c>AuthService.GetPermissions</c>), que es lo que evalúa Blazor.
    /// </summary>
    public const string CanAdministrar = "CanAdministrar";
}
