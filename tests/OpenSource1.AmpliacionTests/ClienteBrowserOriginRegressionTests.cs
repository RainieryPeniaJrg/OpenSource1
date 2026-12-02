/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using OpenSource1.AmpliacionTests.TestInfrastructure;
namespace OpenSource1.AmpliacionTests;

// Real client middleware/Razor/CSRF in TestServer, dependency double; NOT real TLS/browser.
// The additive BrowserOriginRegression_TrustedTls case supplies the separate deployed proof.
public sealed class ClienteBrowserOriginRegressionTests
{
    [Fact]
    public async Task FormResponsePreservesSameOriginReferrerForBrowserPost()
    {
        await using var f=new ClienteFactory();using var c=f.Client();using var response=await c.GetAsync("/cliente/acceso");
        Assert.Equal(HttpStatusCode.OK,response.StatusCode);
        Assert.Equal("same-origin",Assert.Single(response.Headers.GetValues("Referrer-Policy")));
        Assert.Contains("form-action 'self'",Assert.Single(response.Headers.GetValues("Content-Security-Policy")));
    }
    [Theory]
    [InlineData("null")][InlineData("https://foreign.invalid")][InlineData("https://localhost:18444")]
    public async Task NullAndForeignOriginsRemainRejectedBeforeLogin(string origin)
    {
        await using var f=new ClienteFactory();using var c=f.Client();using var request=new HttpRequestMessage(HttpMethod.Post,"/cliente/acceso");
        request.Headers.TryAddWithoutValidation("Origin",origin);request.Content=new FormUrlEncodedContent(new Dictionary<string,string>());
        using var response=await c.SendAsync(request);Assert.Equal(HttpStatusCode.BadRequest,response.StatusCode);Assert.Equal(0,f.LoginCalls);
    }
    [Fact]
    public async Task SameOriginStillRequiresRealAntiforgery()
    {
        await using var f=new ClienteFactory();using var c=f.Client();using var request=new HttpRequestMessage(HttpMethod.Post,"/cliente/acceso");
        request.Headers.TryAddWithoutValidation("Origin",ClienteFactory.Origin);request.Content=new FormUrlEncodedContent(new Dictionary<string,string>());
        using var response=await c.SendAsync(request);Assert.Equal(HttpStatusCode.BadRequest,response.StatusCode);Assert.Equal(0,f.LoginCalls);
    }
}
