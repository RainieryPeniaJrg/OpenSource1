/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.Configuration;
using OpenSource1.Application.Security;

namespace OpenSource1.SmokeTests.Application.Security;

public sealed class ProductionHttpSecurityTests
{
    [Fact]
    public void Proxy_ConfiaSoloEnDireccionesExplicitasYUnSalto()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        { ["ReverseProxy:KnownProxies:0"] = "10.77.0.10" }).Build();
        var options = new ForwardedHeadersOptions();
        ProductionHttpSecurity.ConfigureProxy(options, configuration);
        Assert.Equal(1, options.ForwardLimit);
        Assert.Contains(System.Net.IPAddress.Parse("10.77.0.10"), options.KnownProxies);
        Assert.DoesNotContain(System.Net.IPAddress.Any, options.KnownProxies);
        Assert.Equal(ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto, options.ForwardedHeaders);
    }

    [Fact]
    public void Proxy_DireccionInvalida_FallaCerrado()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        { ["ReverseProxy:KnownProxies:0"] = "*" }).Build();
        Assert.Throws<InvalidOperationException>(() => ProductionHttpSecurity.ConfigureProxy(new(), configuration));
    }
}
