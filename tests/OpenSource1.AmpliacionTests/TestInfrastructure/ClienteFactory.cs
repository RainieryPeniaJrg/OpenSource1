/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias ClienteApp;
using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Http;
using Microsoft.Extensions.Logging;
using OpenSource1.Application.Services.Auth.Dtos;

namespace OpenSource1.AmpliacionTests.TestInfrastructure;

/// <summary>Real client pipeline/CSRF/cookie/Razor. Faithful TestServer peer metadata, NOT TLS proof.</summary>
public sealed class ClienteFactory : WebApplicationFactory<ClienteApp::Program>
{
    public const string Origin="https://localhost:18443";
    public string UserId { get; set; }="A";
    public string[] Roles { get; set; }=["Administrador"];
    public int MeStatus { get; set; }=200;
    public int ProductStatus { get; set; }=200;
    public int LoginCalls;public int MeCalls;public int ProductCalls;
    public readonly string Token=Convert.ToHexString(RandomNumberGenerator.GetBytes(48));
    public readonly string Password=Convert.ToHexString(RandomNumberGenerator.GetBytes(12));
    public readonly ClienteTestClock Clock=new();
    public string RuntimeEnvironment { get; set; }="Production";
    public string? KeysPath { get; set; }
    public bool FailTicket { get; set; }
    public string Peer { get; set; }="10.247.139.2";
    public string PublicOrigin { get; set; }=Origin+"/";
    public string LocalSetting { get; set; }="true";
    public string PublishedSetting { get; set; }="false";
    public string? MeUserId { get; set; }
    public string? CatalogJson { get; set; }
    public Func<HttpRequestMessage,CancellationToken,Task<HttpResponseMessage>>? Override { get; set; }
    public HttpClient Client()=>CreateClient(new(){AllowAutoRedirect=false,BaseAddress=new Uri(Origin)});
    public async Task<(HttpClient Client,HttpResponseMessage Response)> Login(HttpClient? client=null)
    {
        client??=Client();using var get=await client.GetAsync("/cliente/acceso");
        var csrf=Csrf(await get.Content.ReadAsStringAsync());
        var response=await client.PostAsync("/cliente/acceso",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=csrf,["UserNameOrEmail"]="reader",["Password"]=Password}));
        return(client,response);
    }
    public static string Csrf(string html)
    {
        var match=Regex.Match(html,"name=\"__RequestVerificationToken\"[^>]*value=\"([^\"]+)\"");
        if(!match.Success)throw new InvalidOperationException("Expected real rendered antiforgery form.");
        return WebUtility.HtmlDecode(match.Groups[1].Value);
    }
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        if(OperatingSystem.IsWindows())throw new PlatformNotSupportedException("Private Unix scratch required");
        var scratch=Environment.GetEnvironmentVariable("AXION_SCRATCH")??throw new InvalidOperationException("Private scratch required");
        if(File.GetUnixFileMode(scratch)!=(UnixFileMode.UserRead|UnixFileMode.UserWrite|UnixFileMode.UserExecute))throw new InvalidOperationException("Private scratch required");
        builder.UseEnvironment(RuntimeEnvironment);
        builder.UseSetting("Runtime:LocalHttps",LocalSetting);builder.UseSetting("Runtime:Published",PublishedSetting);
        builder.UseSetting("PublicUrls:PublicWebUrl",PublicOrigin);
        builder.UseSetting("ReverseProxy:KnownProxies:0",Peer);
        KeysPath??=Path.Combine(scratch,"cliente-keys-"+Guid.NewGuid().ToString("N"));
        builder.UseSetting("Storage:KeysPath",KeysPath);
        builder.ConfigureLogging(l=>l.ClearProviders());
        builder.ConfigureServices(s=>{
            s.AddSingleton<TimeProvider>(Clock);s.AddSingleton<IStartupFilter>(new Transport());
            s.PostConfigure<Microsoft.AspNetCore.Authentication.Cookies.CookieAuthenticationOptions>("AxionERP.Cliente",o=>o.Events.OnSigningIn=ctx=>{
                if(FailTicket)throw new InvalidOperationException("Private simulated ticket failure");return Task.CompletedTask;
            });
            s.ConfigureAll<HttpClientFactoryOptions>(o=>o.HttpMessageHandlerBuilderActions.Add(b=>b.PrimaryHandler=new Upstream(this)));
        });
    }
    private sealed class Transport:IStartupFilter
    {
        public Action<IApplicationBuilder> Configure(Action<IApplicationBuilder> next)=>app=>{
            app.Use(async(ctx,n)=>{
                var testPeer=ctx.Request.Headers["X-Test-Peer"].ToString();ctx.Request.Headers.Remove("X-Test-Peer");
                ctx.Connection.RemoteIpAddress=IPAddress.Parse(string.IsNullOrEmpty(testPeer)?"10.247.139.2":testPeer);
                if(!ctx.Request.Headers.ContainsKey("X-Forwarded-Proto"))ctx.Request.Headers["X-Forwarded-Proto"]="https";
                await n();
            });next(app);
        };
    }
    private sealed class Upstream(ClienteFactory f):HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage r,CancellationToken ct)
        {
            if(r.RequestUri!.AbsolutePath=="/api/auth/login")Interlocked.Increment(ref f.LoginCalls);
            else if(r.RequestUri.AbsolutePath=="/api/auth/me")Interlocked.Increment(ref f.MeCalls);
            else Interlocked.Increment(ref f.ProductCalls);
            if(f.Override is not null)return await f.Override(r,ct);
            if(r.RequestUri.AbsolutePath=="/api/auth/login")return new(HttpStatusCode.OK){Content=JsonContent.Create(new AuthResponse(f.UserId,"reader@invalid","Reader",f.Roles,[],f.Token,f.Clock.GetUtcNow().AddMinutes(30)))};
            if(r.Headers.Authorization?.Scheme!="Bearer"||r.Headers.Authorization.Parameter!=f.Token)throw new InvalidOperationException("Invalid private bearer binding");
            if(r.RequestUri.AbsolutePath=="/api/auth/me")return new((HttpStatusCode)f.MeStatus){Content=f.MeStatus==200?JsonContent.Create(new CurrentUserResponse(f.MeUserId??f.UserId,"reader","reader@invalid",null,f.Roles,[])):null};
            if(f.ProductStatus!=200)return new((HttpStatusCode)f.ProductStatus);
            return new(HttpStatusCode.OK){Content=new StringContent(r.RequestUri.AbsolutePath=="/api/productos"?(f.CatalogJson??"{\"items\":["+ClienteHttpTests.ProductJson+"],\"pagina\":1,\"tamanoPagina\":20,\"total\":1,\"totalPaginas\":1}"):ClienteHttpTests.ProductJson,System.Text.Encoding.UTF8,"application/json")};
        }
    }
}
