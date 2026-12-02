/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
namespace OpenSource1.Application.Security;

/// <summary>Schema2 local TLS boundary; evaluated against the original transport peer.</summary>
public static class LocalHttpsIngress
{
    public static IApplicationBuilder UseLocalHttpsIngress(this IApplicationBuilder app,IConfiguration config,bool api)
    {
        if(!config.GetValue<bool>("Runtime:LocalHttps"))return app;
        if(config.GetValue<bool>("Runtime:Published"))throw new InvalidOperationException("Local and published ingress are mutually exclusive.");
        static Uri Root(string? value)
        {
            if(!Uri.TryCreate(value,UriKind.Absolute,out var u)||u.Scheme!="https"||u.Host!="localhost"||u.Port<1024||u.IsDefaultPort||u.AbsolutePath!="/"||u.UserInfo!=""||u.Query!=""||u.Fragment!=""||value!=u.GetLeftPart(UriPartial.Authority)+"/")
                throw new InvalidOperationException("Explicit localhost root HTTPS origin and port required.");
            return u;
        }
        var web=Root(config["PublicUrls:PublicWebUrl"]);var rest=Root(config["PublicUrls:PublicApiUrl"]);
        if(web.Port==rest.Port)throw new InvalidOperationException("Distinct TLS origins required.");
        var peers=config.GetSection("ReverseProxy:KnownProxies").GetChildren().Select(x=>IPAddress.Parse(x.Value!)).ToArray();
        if(peers.Length!=1||peers[0].Equals(IPAddress.Any)||peers[0].Equals(IPAddress.IPv6Any))throw new InvalidOperationException("Exactly one gateway transport peer required.");
        var expected=api?rest:web;
        return app.Use(async(ctx,next)=>{
            var r=ctx.Request;var peer=ctx.Connection.RemoteIpAddress;
            if(peer?.IsIPv4MappedToIPv6==true)peer=peer.MapToIPv4();
            var internalApi=api&&string.Equals(r.Host.Value,"api:8080",StringComparison.OrdinalIgnoreCase)&&!r.Headers.ContainsKey("Origin");
            if(!internalApi&&(peer is null||!peer.Equals(peers[0])||!string.Equals(r.Host.Value,expected.Authority,StringComparison.OrdinalIgnoreCase)||
                (r.Headers.TryGetValue("Origin",out var origins)&&(origins.Count!=1||(origins[0]!=web.GetLeftPart(UriPartial.Authority)&&(!api||origins[0]!=rest.GetLeftPart(UriPartial.Authority)))))||
                r.Headers.ContainsKey("Forwarded")||r.Headers.ContainsKey("X-Forwarded-Host")||r.Headers.ContainsKey("X-Forwarded-Prefix")||r.Headers.Keys.Any(k=>k.StartsWith("X-Original-",StringComparison.OrdinalIgnoreCase))||
                r.Headers["X-Forwarded-Proto"].Count!=1||r.Headers["X-Forwarded-Proto"]!="https"))
            {ctx.Response.StatusCode=StatusCodes.Status400BadRequest;return;}
            await next();
        });
    }
}
