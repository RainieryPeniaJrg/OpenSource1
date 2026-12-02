/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using OpenSource1.Application.Security;
using OpenSource1.Application.Services.Auth;

namespace OpenSource1.Api.Security;

public sealed record AccesoNotificaciones(string? UserId, int Status);

/// <summary>Module-local, fresh authority check before model binding or any store operation.</summary>
public sealed class NotificacionesAccessGate(IAuthService auth) : IAsyncResourceFilter
{
    internal const string ReaderKey = "AxionERP.Notificaciones.Reader";
    private static bool Allowed(IEnumerable<string> roles) => roles.Any(r =>
        r is ApplicationRoles.Administrator or ApplicationRoles.Supervisor);

    public async Task<AccesoNotificaciones> CheckAsync(ClaimsPrincipal principal, CancellationToken ct)
    {
        var ids = principal.FindAll(ClaimTypes.NameIdentifier).ToArray();
        if (principal.Identity?.IsAuthenticated != true || ids.Length == 0 || ids.Any(c => string.IsNullOrWhiteSpace(c.Value)))
            return new(null, StatusCodes.Status401Unauthorized);
        var id = ids[0].Value;
        if (ids.Length != 1)
        {
            // The production issuer signs sub plus an explicit NameIdentifier. JWT inbound
            // mapping annotates ONLY the former; two arbitrary explicit duplicates remain ambiguous.
            const string shortType = "http://schemas.xmlsoap.org/ws/2005/05/identity/claimproperties/ShortTypeName";
            if (ids.Length != 2 || ids.Any(c => !string.Equals(c.Value, id, StringComparison.Ordinal)) ||
                ids.Count(c => c.Properties.TryGetValue(shortType, out var original) && original == "sub") != 1 ||
                ids.Count(c => !c.Properties.ContainsKey(shortType)) != 1)
                return new(null, StatusCodes.Status401Unauthorized);
        }
        OpenSource1.Application.Services.Auth.Dtos.CurrentUserResponse? current;
        try { current = await auth.GetCurrentUserAsync(id, ct); }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception) { return new(null, StatusCodes.Status503ServiceUnavailable); }
        if (current is null || !string.Equals(current.UserId, id, StringComparison.Ordinal))
            return new(null, StatusCodes.Status401Unauthorized);
        if (!Allowed(principal.FindAll(ClaimTypes.Role).Select(c => c.Value)) || !Allowed(current.Roles))
            return new(null, StatusCodes.Status403Forbidden);
        return new(id, StatusCodes.Status200OK);
    }

    public async Task OnResourceExecutionAsync(ResourceExecutingContext context, ResourceExecutionDelegate next)
    {
        var access = await CheckAsync(context.HttpContext.User, context.HttpContext.RequestAborted);
        if (access.Status != StatusCodes.Status200OK)
        {
            context.Result = new ObjectResult(new ProblemDetails
            {
                Status = access.Status,
                Title = access.Status switch
                {
                    401 => "Debe autenticarse para acceder a este recurso.",
                    403 => "No tiene permisos suficientes para realizar esta operación.",
                    _ => "No fue posible verificar el acceso. Intente nuevamente."
                }
            }) { StatusCode = access.Status };
            return;
        }
        context.HttpContext.Items[ReaderKey] = access.UserId;
        await next();
    }
}