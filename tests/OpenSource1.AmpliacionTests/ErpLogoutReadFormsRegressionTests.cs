/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text.RegularExpressions;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection("AmpliacionSerial")]
public sealed class ErpLogoutReadFormsRegressionTests
{
    [Fact]
    public async Task RenderedReadFilterLabelExcludesOptionText()
    {
        using var factory=new BlazorFactory();using var client=await factory.Signed();
        using var response=await client.GetAsync("/notificaciones?soloNoLeidas=true");
        Assert.Equal(HttpStatusCode.OK,response.StatusCode);
        var html=WebUtility.HtmlDecode(await response.Content.ReadAsStringAsync());
        var label=Regex.Match(html,"<label[^>]*for=\"notificaciones-unread\"[^>]*>(.*?)</label>",RegexOptions.Singleline);
        Assert.True(label.Success,"Actual notification filter label required");
        Assert.Equal("Lectura",Regex.Replace(label.Groups[1].Value,"<[^>]*>","").Trim());
        Assert.Contains("id=\"notificaciones-unread\" name=\"soloNoLeidas\"",html);
    }

    [Fact]
    public async Task LogoutMinimalEndpointUsesNativeFormAndValidCsrf()
    {
        using var factory=new BlazorFactory();using var client=await factory.Signed();
        using var page=await client.GetAsync("/notificaciones");var html=await page.Content.ReadAsStringAsync();
        var form=Regex.Match(html,"<form[^>]*action=\"/account/logout\"[^>]*>(.*?)</form>",RegexOptions.Singleline);
        Assert.True(form.Success,"Actual ERP logout form required");
        Assert.DoesNotContain("data-enhance",form.Value.Split('>')[0]);
        var token=ClienteFactory.Csrf(form.Value);
        using var response=await client.PostAsync("/account/logout",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=token}));
        Assert.Equal(HttpStatusCode.Found,response.StatusCode);
        Assert.Equal("\"cache\", \"cookies\", \"storage\"",Assert.Single(response.Headers.GetValues("Clear-Site-Data")));
        using var state=await client.GetAsync("/__t2/state");
        Assert.Contains("\"hasToken\":false",await state.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task LogoutRejectsMissingOrInvalidCsrfWithoutClearingSession(bool invalid)
    {
        using var factory=new BlazorFactory();using var client=await factory.Signed();
        using var response=await client.PostAsync("/account/logout",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=invalid?"invalid":""}));
        Assert.Equal(HttpStatusCode.BadRequest,response.StatusCode);
        Assert.False(response.Headers.Contains("Clear-Site-Data"));
        using var state=await client.GetAsync("/__t2/state");
        Assert.Contains("\"hasToken\":true",await state.Content.ReadAsStringAsync());
    }
}
