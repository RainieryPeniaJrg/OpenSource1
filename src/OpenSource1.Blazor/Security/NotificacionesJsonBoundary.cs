/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Diagnostics;

namespace OpenSource1.Blazor.Security;

public static class NotificacionesJsonBoundary
{
    private static bool IsSummary(HttpContext http) => HttpMethods.IsGet(http.Request.Method)
        && string.Equals(http.Request.Path.Value,"/notificaciones/resumen",StringComparison.Ordinal);

    // Must be inside status pages and before authentication/challenges. Never depend on inferred endpoint metadata.
    public static IApplicationBuilder UseNotificacionesJsonBoundary(this IApplicationBuilder app) => app.Use(async (http,next)=>
    {
        if(!IsSummary(http)) { await next(); return; }
        if(http.Features.Get<IStatusCodePagesFeature>() is {} pages) pages.Enabled=false;
        http.Response.Headers.CacheControl="no-store";
        try { await next(); }
        catch(OperationCanceledException) when(http.RequestAborted.IsCancellationRequested) { throw; }
        catch(Exception) when(!http.Response.HasStarted)
        {
            http.Response.Clear();
            await WriteError(http,500,"error_local");
        }
    });

    public static void ConfigureCookieRedirects(CookieAuthenticationOptions options)
    {
        var login=options.Events.OnRedirectToLogin;
        var denied=options.Events.OnRedirectToAccessDenied;
        options.Events.OnRedirectToLogin=ctx=>IsSummary(ctx.HttpContext)
            ? WriteError(ctx.HttpContext,401,"sesion_no_valida") : login(ctx);
        options.Events.OnRedirectToAccessDenied=ctx=>IsSummary(ctx.HttpContext)
            ? WriteError(ctx.HttpContext,403,"acceso_denegado") : denied(ctx);
    }
    private static async Task WriteError(HttpContext http,int status,string code)
    {
        http.Response.StatusCode=status; http.Response.Headers.Remove("Location");
        http.Response.Headers.CacheControl="no-store";
        await http.Response.WriteAsJsonAsync(new {status,code},http.RequestAborted);
    }
}
