/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using OpenSource1.Application.Security;

namespace OpenSource1.Parte3Tests.Security;

public sealed class TailnetProxyTests
{
    private static ForwardedHeadersOptions Options(params string[] peers)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(peers.Select((p, i) =>
            new KeyValuePair<string, string?>($"ReverseProxy:KnownProxies:{i}", p))).Build();
        var options = new ForwardedHeadersOptions();
        ProductionHttpSecurity.ConfigureProxy(options, config);
        return options;
    }

    [Fact]
    public void StrictKnownProxySet_OnlyExplicitPeer()
    {
        var o = Options("172.16.230.10");
        Assert.Empty(o.KnownIPNetworks);
        Assert.Equal(new[] { IPAddress.Parse("172.16.230.10") }, o.KnownProxies);
        Assert.Equal(1, o.ForwardLimit);
        Assert.Equal(ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto, o.ForwardedHeaders);
    }

    [Theory]
    [InlineData("127.0.0.2")]
    [InlineData("::1")]
    [InlineData("172.16.230.11")]
    [InlineData(null)]
    public async Task NonProxyCannotSpoofHttps(string? peer)
    {
        var http = await Invoke(peer, Options("172.16.230.10"));
        Assert.Equal("http", http.Request.Scheme);
        Assert.Equal("exact.example", http.Request.Host.Value);
    }

    [Theory]
    [InlineData("172.16.230.10")]
    [InlineData("::ffff:172.16.230.10")]
    public async Task ExplicitProxyRestoresOnlyOneHop(string peer)
    {
        var http = await Invoke(peer, Options("172.16.230.10"));
        Assert.Equal("https", http.Request.Scheme);
        Assert.Equal("100.80.1.1", http.Connection.RemoteIpAddress!.ToString());
        Assert.Equal("198.51.100.12", http.Request.Headers["X-Forwarded-For"]);
        Assert.Equal("exact.example", http.Request.Host.Value);
    }

    [Fact]
    public async Task NoConfiguredProxy_DisablesForwardingRatherThanTrustEveryone()
    {
        var http = await Invoke("127.0.0.2", Options());
        Assert.Equal("http", http.Request.Scheme);
    }

    private static async Task<DefaultHttpContext> Invoke(string? peer, ForwardedHeadersOptions options)
    {
        var http = new DefaultHttpContext();
        http.Connection.RemoteIpAddress = peer is null ? null : IPAddress.Parse(peer);
        http.Request.Scheme = "http";
        http.Request.Host = new HostString("exact.example");
        http.Request.Headers["X-Forwarded-Proto"] = "http, https";
        http.Request.Headers["X-Forwarded-For"] = "198.51.100.12, 100.80.1.1";
        http.Request.Headers["X-Forwarded-Host"] = "evil.example";
        var services = new Microsoft.Extensions.DependencyInjection.ServiceCollection();
        services.AddLogging();
        services.AddSingleton<IOptions<ForwardedHeadersOptions>>(Microsoft.Extensions.Options.Options.Create(options));
        using var provider = services.BuildServiceProvider();
        var app = new ApplicationBuilder(provider);
        app.UseVerifiedForwardedHeaders();
        app.Run(_ => Task.CompletedTask);
        await app.Build()(http);
        return http;
    }
}
