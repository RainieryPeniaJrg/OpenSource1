/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using OpenSource1.Cliente.Security;
namespace OpenSource1.Cliente.Services;
public sealed record ClienteAccessResult(int Status,ClienteSession? Session);

/// <summary>No cross-request authorization cache. Only a current HTTP /auth/me grants consultation.</summary>
public sealed class ClienteAccess(ClienteSessionVault vault,ClienteApiClient api)
{
    public async Task InvalidateAsync(HttpContext context)
    {
        var handle=context.User.FindFirstValue(ClienteAuthentication.HandleClaim);var id=context.User.FindFirstValue(ClaimTypes.NameIdentifier);
        if(handle is not null&&id is not null)vault.Remove(handle,id);
        await context.SignOutAsync(ClienteAuthentication.Scheme);
    }
    public async Task<ClienteAccessResult> CheckAsync(HttpContext context,CancellationToken ct)
    {
        var handle=context.User.FindFirstValue(ClienteAuthentication.HandleClaim);var id=context.User.FindFirstValue(ClaimTypes.NameIdentifier);
        if(context.User.Identity?.IsAuthenticated!=true||handle is null||id is null||!vault.TryGet(handle,id,out var session))
        {await InvalidateAsync(context);return new(401,null);}
        var result=await api.MeAsync(session!,ct);
        if(result.Status==401||(result.Status==200&&result.Data?.UserId!=id))
        {await InvalidateAsync(context);return new(401,null);}
        if(result.Status!=200||result.Data is null)return new(result.Status==403?403:503,null);
        if(!result.Data.Roles.Any(role=>role is "Administrador" or "Supervisor" or "Ejecutor" or "Vendedor"))return new(403,null);
        // A rotation/logout that completed during identity I/O must not authorize a later data call.
        if(!vault.TryGet(handle,id,out var current)){await InvalidateAsync(context);return new(401,null);}
        return new(200,current);
    }
}
