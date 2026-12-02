/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Authorization;
using OpenSource1.Application.Security;

namespace OpenSource1.Blazor.Security;

/// <summary>
/// Políticas coarse del host Blazor: cada una exige el claim "permission" que la API emite al iniciar sesión (ver
/// AuthService.GetPermissions). Definición única para Program.cs y para los tests del registro de módulos.
/// </summary>
public static class PoliticasBlazor
{
    public static readonly string[] Todas =
    [
        ApplicationPolicies.CanAdd,
        ApplicationPolicies.CanModify,
        ApplicationPolicies.CanDelete,
        ApplicationPolicies.CanConsult,
        ApplicationPolicies.CanAdministrar,
    ];

    public static void Configurar(AuthorizationOptions options)
    {
        foreach (var politica in Todas)
        {
            options.AddPolicy(politica, policy => policy.RequireClaim("permission", politica));
        }
        options.AddPolicy(ApplicationPolicies.CanCapturarFactura, policy => policy
            .RequireAuthenticatedUser()
            .RequireAssertion(context => context.User.HasClaim("permission", ApplicationPolicies.CanAdd)
                || context.User.HasClaim("permission", Permisos.Facturacion.Factura.Capturar)));
        options.AddPolicy(ApplicationPolicies.CanEmitirFactura, policy => policy
            .RequireAuthenticatedUser()
            .RequireAssertion(context => context.User.HasClaim("permission", ApplicationPolicies.CanModify)
                || context.User.HasClaim("permission", Permisos.Facturacion.Factura.Emitir)));
    }
}
