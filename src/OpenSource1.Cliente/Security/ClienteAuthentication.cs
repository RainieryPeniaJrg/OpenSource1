/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.DataProtection;
using System.Security.Claims;
namespace OpenSource1.Cliente.Security;

public static class ClienteAuthentication
{
    public const string Scheme="AxionERP.Cliente";
    public const string HandleClaim="cliente_handle";
    public static IServiceCollection AddClienteAuthentication(this IServiceCollection services,IConfiguration configuration)
    {
        var keys=configuration["Storage:KeysPath"];
        if(string.IsNullOrWhiteSpace(keys)||!Path.IsPathFullyQualified(keys))throw new InvalidOperationException("Explicit private client keyring required.");
        Directory.CreateDirectory(keys);
        if(!OperatingSystem.IsWindows())File.SetUnixFileMode(keys,UnixFileMode.UserRead|UnixFileMode.UserWrite|UnixFileMode.UserExecute);
        services.AddDataProtection().SetApplicationName(Scheme).PersistKeysToFileSystem(new DirectoryInfo(keys));
        services.AddSingleton<TimeProvider>(TimeProvider.System);
        services.AddSingleton<ClienteSessionVault>();
        services.AddAuthentication(Scheme).AddCookie(Scheme,o=>{
            o.Cookie.Name="AxionERP.Cliente.Auth";o.Cookie.Path="/cliente";o.Cookie.Domain=null;
            o.Cookie.SecurePolicy=CookieSecurePolicy.Always;o.Cookie.HttpOnly=true;o.Cookie.SameSite=SameSiteMode.Lax;
            o.LoginPath="/acceso";o.AccessDeniedPath="/estado";o.SlidingExpiration=false;
            o.Events.OnValidatePrincipal=async ctx=>{
                var handle=ctx.Principal?.FindFirstValue(HandleClaim);var id=ctx.Principal?.FindFirstValue(ClaimTypes.NameIdentifier);
                if(handle is null||id is null||!ctx.HttpContext.RequestServices.GetRequiredService<ClienteSessionVault>().TryGet(handle,id,out var entry)||ctx.Properties.ExpiresUtc>entry!.ExpiresAtUtc)
                {ctx.RejectPrincipal();await ctx.HttpContext.SignOutAsync(Scheme);}
            };
            o.Events.OnRedirectToLogin=ctx=>{
                ctx.Response.Redirect("/cliente/acceso?returnUrl="+Uri.EscapeDataString(ClienteReturnUrl.Normalize(ctx.Request.PathBase+ctx.Request.Path+ctx.Request.QueryString)));
                return Task.CompletedTask;
            };
        });
        services.AddOptions<CookieAuthenticationOptions>(Scheme).Configure<TimeProvider>((o,clock)=>o.TimeProvider=clock);
        services.AddAuthorization();
        services.AddAntiforgery(o=>{
            o.Cookie.Name="AxionERP.Cliente.Antiforgery";o.Cookie.Path="/cliente";o.Cookie.Domain=null;
            o.Cookie.SecurePolicy=CookieSecurePolicy.Always;o.Cookie.HttpOnly=true;o.Cookie.SameSite=SameSiteMode.Lax;
        });
        return services;
    }
}
