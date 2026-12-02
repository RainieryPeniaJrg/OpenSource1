/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Cliente.Security;
using OpenSource1.Cliente.Services;
var builder=WebApplication.CreateBuilder(args);
// Do not emit outbound authorization/credentials, request query strings or exception payloads.
builder.Logging.AddFilter("System.Net.Http.HttpClient",LogLevel.None);
builder.Logging.AddFilter("Microsoft.AspNetCore",LogLevel.None);
builder.Services.AddRazorPages();
builder.Services.AddClienteAuthentication(builder.Configuration);
builder.Services.AddHttpClient<ClienteApiClient>(http=>http.Timeout=Timeout.InfiniteTimeSpan)
    .ConfigurePrimaryHttpMessageHandler(()=>new SocketsHttpHandler{AllowAutoRedirect=false,UseCookies=false});
builder.Services.AddScoped<ClienteAccess>();
var app=builder.Build();
// Same sanitized boundary in Development and Production; never install DeveloperExceptionPage.
app.Use(async(ctx,next)=>{
    try { await next(); }
    catch(Exception)
    {
        if(ctx.Response.HasStarted){ctx.Abort();return;}
        ctx.Response.Clear();ctx.Response.StatusCode=503;ctx.Response.ContentType="text/html; charset=utf-8";
        ctx.Response.Headers.CacheControl="no-store";
        await ctx.Response.WriteAsync("<!doctype html><html lang=\"es\"><title>Servicio no disponible</title><h1>Servicio no disponible</h1><p>Inténtalo de nuevo.</p></html>");
    }
});
app.UseClienteIngress(builder.Configuration);
// Client-local fallback only; routing failures do not expose framework/source diagnostics.
app.UseStatusCodePages(async status=>{
    var response=status.HttpContext.Response;
    if(response.StatusCode!=404)return;
    response.ContentType="text/html; charset=utf-8";
    await response.WriteAsync("<!doctype html><html lang=\"es\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>Página no encontrada · AxionERP Consulta</title><link rel=\"stylesheet\" href=\"/cliente/cliente.css\"><main><p>AxionERP Consulta</p><h1>Página no encontrada</h1><p>Revisa la dirección solicitada.</p><a href=\"/cliente/\">Volver al catálogo</a></main></html>");
});
app.UseStaticFiles();app.UseRouting();app.UseAuthentication();app.UseAuthorization();
app.MapRazorPages();app.Run();
public partial class Program { }
