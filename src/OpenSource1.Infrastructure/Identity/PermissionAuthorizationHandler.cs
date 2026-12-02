/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Authorization;

namespace OpenSource1.Infrastructure.Identity;

/// <summary>
/// Requisito de autorización para un permiso fino del catálogo (<see cref="Permisos"/>), p.ej.
/// <c>"maestros.socio.consultar"</c>. Lo crea <see cref="PermissionPolicyProvider"/> al resolver
/// una política nombrada <c>"permiso:&lt;permiso&gt;"</c>.
/// </summary>
public sealed class PermissionRequirement(string permiso) : IAuthorizationRequirement
{
    public string Permiso { get; } = permiso;
}

/// <summary>
/// Evalúa un <see cref="PermissionRequirement"/> contra los claims <c>"permission"</c> emitidos
/// por <c>AuthService</c> — el mismo claim type que usan hoy las 4 políticas coarse
/// (<see cref="OpenSource1.Application.Security.ApplicationPolicies"/>) y que consume
/// Blazor (Login.razor / Program.cs) sin cambios.
/// </summary>
public sealed class PermissionAuthorizationHandler : AuthorizationHandler<PermissionRequirement>
{
    protected override Task HandleRequirementAsync(
        AuthorizationHandlerContext context,
        PermissionRequirement requirement)
    {
        var tienePermiso = context.User.Claims.Any(claim =>
            claim.Type == "permission" &&
            string.Equals(claim.Value, requirement.Permiso, StringComparison.OrdinalIgnoreCase));

        if (tienePermiso)
        {
            context.Succeed(requirement);
        }

        return Task.CompletedTask;
    }
}
