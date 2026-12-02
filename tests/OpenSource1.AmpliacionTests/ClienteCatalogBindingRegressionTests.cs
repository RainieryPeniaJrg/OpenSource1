/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text.RegularExpressions;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection("AmpliacionSerial")]
public sealed class ClienteCatalogBindingRegressionTests
{
    [Theory]
    [InlineData("?codigo=P01&precioVenta=12.50&existencia=3.125")]
    [InlineData("?nombre=A%20%26%20B&pagina=2&tamanoPagina=1")]
    [InlineData("?codigo=%252F%253Fevil&nombre=%C3%B1&codigo=other")]
    public async Task CanonicalClientRedirectPreservesExactQuery(string query)
    {
        using var factory=new ClienteFactory();using var client=factory.Client();
        using var response=await client.GetAsync("/cliente"+query);
        Assert.Equal(308,(int)response.StatusCode);
        Assert.Equal("/cliente/"+query,response.Headers.Location?.OriginalString);
        Assert.Equal("same-origin",Assert.Single(response.Headers.GetValues("Referrer-Policy")));
    }

    [Fact]
    public async Task RenderedCatalogGetFormTargetsCanonicalPath()
    {
        using var factory=new ClienteFactory();var login=await factory.Login();using var client=login.Client;using var signed=login.Response;
        using var response=await client.GetAsync("/cliente/?codigo=P01&precioVenta=12.50&existencia=3.125");
        Assert.Equal(HttpStatusCode.OK,response.StatusCode);
        var html=WebUtility.HtmlDecode(await response.Content.ReadAsStringAsync());
        var form=Regex.Match(html,"<form[^>]*aria-label=\"Filtros del catálogo\"[^>]*>");
        Assert.True(form.Success,"Actual rendered catalog filter form required");
        Assert.Contains("method=\"get\"",form.Value);
        Assert.Contains("action=\"/cliente/\"",form.Value);
        Assert.Matches("name=\"codigo\"[^>]*value=\"P01\"",html);
        Assert.Matches("name=\"precioVenta\"[^>]*value=\"12.50\"",html);
        Assert.Matches("name=\"existencia\"[^>]*value=\"3.125\"",html);
    }
}
