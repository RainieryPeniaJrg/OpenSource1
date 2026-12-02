/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace OpenSource1.Application.Security;

public static class ProductionHttpSecurity
{
    public static void ConfigureProxy(ForwardedHeadersOptions options, IConfiguration configuration)
    {
        options.ForwardLimit = 1;
        options.KnownProxies.Clear();
        options.KnownIPNetworks.Clear();
        var entries = configuration.GetSection("ReverseProxy:KnownProxies").GetChildren().ToArray();
        options.ForwardedHeaders = entries.Length == 0 ? ForwardedHeaders.None
            : ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto;
        foreach (var entry in entries)
        {
            if (!IPAddress.TryParse(entry.Value, out var address) || address.Equals(IPAddress.Any) || address.Equals(IPAddress.IPv6Any))
                throw new InvalidOperationException("ReverseProxy:KnownProxies requires explicit IP addresses.");
            options.KnownProxies.Add(address);
        }
    }

    public static IApplicationBuilder UseVerifiedForwardedHeaders(this IApplicationBuilder app)
    {
        // The framework treats a null peer as eligible even with a nonempty allowlist.
        app.Use(async (context, next) =>
        {
            if (context.Connection.RemoteIpAddress is null)
            {
                context.Request.Headers.Remove("X-Forwarded-For");
                context.Request.Headers.Remove("X-Forwarded-Proto");
            }
            await next();
        });
        return app.UseForwardedHeaders();
    }

    public static void AddProductionHttpSecurity(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<ForwardedHeadersOptions>(options => ConfigureProxy(options, configuration));
        services.AddHealthChecks();
    }
}
