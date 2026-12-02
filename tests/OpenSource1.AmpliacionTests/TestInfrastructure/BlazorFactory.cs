/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using System.Net;
using System.Net.Http.Json;
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Http;
using Microsoft.Extensions.Logging;
using OpenSource1.Application.Features.Notificaciones;
using OpenSource1.Application.Security;

namespace OpenSource1.AmpliacionTests.TestInfrastructure;

/// <summary>Real ERP pipeline/cookies/CSRF/SSR; only outbound HTTP is replaced. No DB or live API.</summary>
public sealed class BlazorFactory : WebApplicationFactory<BlazorApp::Program>
{
    public int Calls { get; private set; }
    public List<(string Method, string Uri, bool Bearer)> Requests { get; } = [];
    public Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>>? Reply { get; set; }
    public int UpstreamStatus { get; set; } = 200;
    public long Count { get; set; } = 7;
    public static readonly Guid Event = Guid.Parse("c10bc7a6-5ff7-4cc3-8c61-6c8c953f6391");
    public static readonly Guid Sale = Guid.Parse("7608d3d0-c763-4c43-b6d1-28a0881b3dda");
    public HttpClient Client() => CreateClient(new() { AllowAutoRedirect=false, BaseAddress=new Uri("https://localhost") });
    public async Task<HttpClient> Signed(string role = "Administrador")
    {
        var c=Client(); using var r=await c.GetAsync("/__t2/session?role="+Uri.EscapeDataString(role));
        r.EnsureSuccessStatusCode(); return c;
    }
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        if (OperatingSystem.IsWindows()) throw new PlatformNotSupportedException("Private Unix scratch required");
        var scratch=Environment.GetEnvironmentVariable("AXION_SCRATCH") ?? throw new InvalidOperationException("AXION_SCRATCH required");
        if (File.GetUnixFileMode(scratch)!=(UnixFileMode.UserRead|UnixFileMode.UserWrite|UnixFileMode.UserExecute)) throw new InvalidOperationException("Private scratch required");
        builder.UseEnvironment("Testing");
        builder.UseSetting("Api:BaseAddress","http://t2-owned.invalid/");
        builder.UseSetting("Storage:KeysPath",Path.Combine(scratch,"bff-keys"));
        builder.ConfigureLogging(l=>l.ClearProviders());
        builder.ConfigureServices(s=>
        {
            s.AddSingleton<IStartupFilter>(new Sessions());
            s.ConfigureAll<HttpClientFactoryOptions>(o=>o.HttpMessageHandlerBuilderActions.Add(b=>b.PrimaryHandler=new Upstream(this)));
        });
    }
    private sealed class Sessions : IStartupFilter
    {
        public Action<IApplicationBuilder> Configure(Action<IApplicationBuilder> next) => app=>
        {
            app.UseSession();
            app.Use(async (ctx,n)=>
            {
                if(ctx.Request.Path=="/__t2/session")
                {
                    var identity=new ClaimsIdentity([new(ClaimTypes.NameIdentifier,"t2-reader"),new(ClaimTypes.Name,"T2 Reader"),new(ClaimTypes.Role,ctx.Request.Query["role"].ToString()),new("permission",ApplicationPolicies.CanConsult)],CookieAuthenticationDefaults.AuthenticationScheme);
                    ctx.Session.SetString(BlazorApp::OpenSource1.Blazor.Security.AuthSessionKeys.AccessToken,"t2-synthetic-server-only");
                    await ctx.SignInAsync(CookieAuthenticationDefaults.AuthenticationScheme,new ClaimsPrincipal(identity));
                    ctx.Response.StatusCode=204; return;
                }
                if(ctx.Request.Path=="/__t2/state")
                {
                    await ctx.Response.WriteAsJsonAsync(new { hasToken=ctx.Session.GetString(BlazorApp::OpenSource1.Blazor.Security.AuthSessionKeys.AccessToken)!=null }); return;
                }
                await n();
            });
            next(app);
        };
    }
    private sealed class Upstream(BlazorFactory f) : HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage r,CancellationToken ct)
        {
            f.Calls++; f.Requests.Add((r.Method.Method,r.RequestUri!.PathAndQuery,r.Headers.Authorization?.Scheme=="Bearer"));
            if(f.Reply!=null) return await f.Reply(r,ct);
            if(f.UpstreamStatus!=200) return new((HttpStatusCode)f.UpstreamStatus) { Content=JsonContent.Create(new { noLeidas=999,detail="not-for-browser" }) };
            if(r.Method==HttpMethod.Post) return new(HttpStatusCode.NoContent);
            if(r.RequestUri.AbsolutePath.EndsWith("/resumen")) return new(HttpStatusCode.OK) { Content=JsonContent.Create(new NotificacionesResumen(f.Count)) };
            return new(HttpStatusCode.OK) { Content=JsonContent.Create(new NotificacionesPagina([new(Event,Sale,"FV & #7",123.45m,"DOP",DateTimeOffset.Parse("2026-11-01T01:02:03Z"),DateTimeOffset.Parse("2026-11-01T01:03:03Z"),false,null)],2,20,41,3)) };
        }
    }
}
