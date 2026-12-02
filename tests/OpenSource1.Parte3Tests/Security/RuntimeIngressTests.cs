/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using OpenSource1.Application.Security;

namespace OpenSource1.Parte3Tests.Security;

public sealed class RuntimeIngressTests
{
    [Theory]
    [InlineData("evil.example", "https://erp.example", "172.16.230.10", false)]
    [InlineData("erp.example:8443", "https://erp.example", "172.16.230.10", false)]
    [InlineData("erp.example", "https://evil.example", "172.16.230.10", false)]
    [InlineData("erp.example", "null", "172.16.230.10", false)]
    [InlineData("erp.example", "https://erp.example:8443", "172.16.230.10", false)]
    [InlineData("erp.example", "https://erp.example,https://evil.example", "172.16.230.10", false)]
    [InlineData("erp.example", "https://erp.example", "172.16.230.11", false)]
    [InlineData("erp.example", "https://erp.example", null, false)]
    [InlineData("erp.example", "https://erp.example", "172.16.230.10", true)]
    public async Task ExactHostOriginPeer_RejectsForeign(string host, string origin, string? peer, bool api)
    {
        var http = await Request(host, origin, peer, api);
        Assert.Equal(400, http.Response.StatusCode);
    }

    [Theory]
    [InlineData("erp.example", "https://erp.example", "172.16.230.10", false)]
    [InlineData("erp.example:8443", "https://erp.example", "172.16.230.10", true)]
    [InlineData("erp.example:8443", "https://erp.example:8443", "172.16.230.10", true)]
    [InlineData("api:8080", null, "172.20.1.2", true)]
    public async Task ExactHostOriginPeer_AcceptsOnlyContract(string host, string? origin, string peer, bool api)
        => Assert.Equal(204, (await Request(host, origin, peer, api)).Response.StatusCode);

    private static async Task<DefaultHttpContext> Request(string host, string? origin, string? peer, bool api)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?> {
            ["PublicUrls:PublicWebUrl"]="https://erp.example/", ["PublicUrls:PublicApiUrl"]="https://erp.example:8443/",
            ["ReverseProxy:KnownProxies:0"]="172.16.230.10", ["Runtime:Published"]="true"
        }).Build();
        var services = new ServiceCollection().AddLogging().BuildServiceProvider();
        var app = new ApplicationBuilder(services);
        app.UseRuntimeIngress(config, api);
        app.Run(c => { c.Response.StatusCode=204; return Task.CompletedTask; });
        var http = new DefaultHttpContext { RequestServices=services };
        http.Request.Method="POST"; http.Request.Host=new HostString(host);
        if (origin is not null) http.Request.Headers.Origin=origin;
        http.Connection.RemoteIpAddress=peer is null ? null : IPAddress.Parse(peer);
        await app.Build()(http);
        return http;
    }
}
