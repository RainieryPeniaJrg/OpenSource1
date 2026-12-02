/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;

namespace OpenSource1.Application.Security;

/// <summary>Checks the original transport peer before forwarded headers replace it.</summary>
public static class RuntimeIngress
{
    public static IApplicationBuilder UseRuntimeIngress(this IApplicationBuilder app, IConfiguration config, bool api)
    {
        if (!config.GetValue<bool>("Runtime:Published")) return app;
        var web = PublicEndpointOptions.Parse(config["PublicUrls:PublicWebUrl"], 443);
        var rest = PublicEndpointOptions.Parse(config["PublicUrls:PublicApiUrl"], 8443);
        var expected = api ? rest : web;
        var proxies = config.GetSection("ReverseProxy:KnownProxies").GetChildren()
            .Select(x => IPAddress.Parse(x.Value!)).ToArray();
        if (proxies.Length != 1 || proxies[0].Equals(IPAddress.Any) || proxies[0].Equals(IPAddress.IPv6Any))
            throw new InvalidOperationException("Published runtime requires exactly one explicit proxy.");
        return app.Use(async (context, next) =>
        {
            var host = context.Request.Host;
            // Internal server-to-server API calls are HTTP, never a public TLS redirect.
            var internalApi = api && host.Value?.Equals("api:8080", StringComparison.OrdinalIgnoreCase) == true
                && !context.Request.Headers.ContainsKey("Origin");
            var peer = context.Connection.RemoteIpAddress;
            if (peer?.IsIPv4MappedToIPv6 == true) peer = peer.MapToIPv4();
            var authority = host.Host?.Equals(expected.Host, StringComparison.OrdinalIgnoreCase) == true
                && (host.Port ?? 443) == expected.Port;
            var origin = context.Request.Headers.Origin;
            var originAllowed = origin.Count == 0 || (origin.Count == 1 &&
                (origin[0] == web.GetLeftPart(UriPartial.Authority) ||
                 api && origin[0] == rest.GetLeftPart(UriPartial.Authority)));
            if (!internalApi && (!authority || peer is null || !proxies.Contains(peer) || !originAllowed))
            {
                context.Response.StatusCode = StatusCodes.Status400BadRequest;
                return;
            }
            await next();
        });
    }
}

public static class PublicEndpointOptions
{
    public static Uri Parse(string? value, int port)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var url) || url.Scheme != "https" || url.Port != port
            || url.AbsolutePath != "/" || url.UserInfo.Length != 0 || url.Query.Length != 0 || url.Fragment.Length != 0)
            throw new InvalidOperationException("Public URL must be a root HTTPS URL on its assigned port.");
        return url;
    }
}
