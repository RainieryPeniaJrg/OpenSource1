/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.TestHost;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using OpenSource1.Application.Security;
namespace OpenSource1.AmpliacionTests;
public class ClienteIngressTests
{
    static async Task<int> Request(string? peer,string host,string? origin=null,string? poison=null,bool api=false)
    {
        var config=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{
            ["Runtime:LocalHttps"]="true",["Runtime:Published"]="false",["PublicUrls:PublicWebUrl"]="https://localhost:18443/",["PublicUrls:PublicApiUrl"]="https://localhost:18444/",["ReverseProxy:KnownProxies:0"]="172.30.250.2"}).Build();
        using var services=new Microsoft.Extensions.DependencyInjection.ServiceCollection().BuildServiceProvider();
        var app=new ApplicationBuilder(services);
        var method=typeof(RuntimeIngress).Assembly.GetType("OpenSource1.Application.Security.LocalHttpsIngress")?.GetMethod("UseLocalHttpsIngress");
        // Baseline used real legacy local pipeline; no import/compile RED manufactured.
        if(method is null)app.UseRuntimeIngress(config,api);else method.Invoke(null,new object[]{app,config,api});
        app.Run(c=>{c.Response.StatusCode=204;return Task.CompletedTask;});
        var context=new DefaultHttpContext{RequestServices=services};context.Connection.RemoteIpAddress=peer is null?null:IPAddress.Parse(peer);
        context.Request.Host=new HostString(host);context.Request.Headers["X-Forwarded-Proto"]="https";
        if(origin is not null)context.Request.Headers["Origin"]=origin;
        if(poison is not null)context.Request.Headers[poison]="evil";
        await app.Build()(context);return context.Response.StatusCode;
    }
    [Fact] public async Task ExactPrefixAndTrustedHttpsPeer_TrustedAuthorityPasses()=>Assert.Equal(204,await Request("172.30.250.2","localhost:18443","https://localhost:18443"));
    [Theory]
    [InlineData(null,"localhost:18443",null,null)]
    [InlineData("172.30.250.3","localhost:18443",null,null)]
    [InlineData("172.30.250.2","evil:18443",null,null)]
    [InlineData("172.30.250.2","localhost:18444",null,null)]
    [InlineData("172.30.250.2","localhost:18443","https://evil",null)]
    [InlineData("172.30.250.2","localhost:18443",null,"X-Forwarded-Host")]
    [InlineData("172.30.250.2","localhost:18443",null,"X-Forwarded-Prefix")]
    [InlineData("172.30.250.2","localhost:18443",null,"Forwarded")]
    [InlineData("172.30.250.2","localhost:18443",null,"X-Original-Host")]
    public async Task ExactPrefixAndTrustedHttpsPeer_UntrustedRejected(string? peer,string host,string? origin,string? poison)=>Assert.Equal(400,await Request(peer,host,origin,poison));
    [Fact] public async Task InternalApiException_RemainsNarrow()=>Assert.Equal(204,await Request("172.30.250.3","api:8080",api:true));
    [Fact] public async Task InternalApiException_WithOriginRejected()=>Assert.Equal(400,await Request("172.30.250.3","api:8080","https://localhost:18443",api:true));
}
