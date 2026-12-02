/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Microsoft.AspNetCore.HttpOverrides;
namespace OpenSource1.Cliente.Security;

public static class ClienteIngress
{
    public static IApplicationBuilder UseClienteIngress(this IApplicationBuilder app,IConfiguration configuration)
    {
        if(!bool.TryParse(configuration["Runtime:LocalHttps"],out var local)||!bool.TryParse(configuration["Runtime:Published"],out var published)||local==published)
            throw new InvalidOperationException("Explicit, non-contradictory client ingress required.");
        var raw=configuration["PublicUrls:PublicWebUrl"];
        if(!Uri.TryCreate(raw,UriKind.Absolute,out var root)||root.Scheme!="https"||root.UserInfo!=""||root.AbsolutePath!="/"||root.Query!=""||root.Fragment!=""||raw!=root.GetLeftPart(UriPartial.Authority)+"/"||
            (local&&(root.Host!="localhost"||root.IsDefaultPort))||(published&&raw!="https://axionerp.tail6fbe70.ts.net/"))
            throw new InvalidOperationException("Explicit approved root HTTPS client origin required.");
        var peers=configuration.GetSection("ReverseProxy:KnownProxies").Get<string[]>();
        if(peers is not {Length:1}||!IPAddress.TryParse(peers[0],out var peer)||IPAddress.Any.Equals(peer)||IPAddress.IPv6Any.Equals(peer))
            throw new InvalidOperationException("One explicit trusted transport peer required.");
        var authority=root.Authority;var origin=root.GetLeftPart(UriPartial.Authority);
        app.Use(async(ctx,next)=>{
            var r=ctx.Request;
            var transportPeer=ctx.Connection.RemoteIpAddress;
            if(transportPeer?.IsIPv4MappedToIPv6==true)transportPeer=transportPeer.MapToIPv4();
            var trustedPeer=peer.IsIPv4MappedToIPv6?peer.MapToIPv4():peer;
            if(transportPeer is null||!transportPeer.Equals(trustedPeer)||
                !string.Equals(r.Host.Value,authority,StringComparison.OrdinalIgnoreCase)||
                (r.Headers.TryGetValue("Origin",out var origins)&&(origins.Count!=1||!string.Equals(origins[0],origin,StringComparison.Ordinal)))||
                r.Headers.ContainsKey("Forwarded")||r.Headers.ContainsKey("X-Forwarded-Host")||r.Headers.ContainsKey("X-Forwarded-Prefix")||
                r.Headers.Keys.Any(k=>k.StartsWith("X-Original-",StringComparison.OrdinalIgnoreCase))||
                r.Headers["X-Forwarded-Proto"].Count!=1||r.Headers["X-Forwarded-Proto"]!="https")
            {ctx.Response.StatusCode=400;return;}
            ctx.Response.Headers.CacheControl="no-store";
            ctx.Response.Headers["X-Content-Type-Options"]="nosniff";
            // A same-origin form POST must retain its non-null Origin; no referrer crosses origins.
            ctx.Response.Headers["Referrer-Policy"]="same-origin";
            ctx.Response.Headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'";
            ctx.Response.Headers["Strict-Transport-Security"]="max-age=31536000";
            await next();
        });
        var forwarded=new ForwardedHeadersOptions{ForwardedHeaders=ForwardedHeaders.XForwardedFor|ForwardedHeaders.XForwardedProto,ForwardLimit=1};
        forwarded.KnownIPNetworks.Clear();forwarded.KnownProxies.Clear();forwarded.KnownProxies.Add(peer);
        app.UseForwardedHeaders(forwarded);
        app.Use(async(ctx,next)=>{
            if(!ctx.Request.IsHttps){ctx.Response.StatusCode=400;return;}
            if(string.Equals(ctx.Request.Path.Value,"/cliente",StringComparison.Ordinal)){ctx.Response.Redirect("/cliente/"+ctx.Request.QueryString,permanent:true,preserveMethod:true);return;}
            if(!ctx.Request.Path.StartsWithSegments("/cliente",StringComparison.Ordinal)||ctx.Request.Path.Value!.Contains("//",StringComparison.Ordinal)){ctx.Response.StatusCode=404;return;}
            await next();
        });
        app.UsePathBase("/cliente");return app;
    }
}
