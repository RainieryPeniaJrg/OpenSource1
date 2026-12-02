/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias ClienteApp;
#pragma warning disable xUnit2012 // Boolean-only secret comparisons prevent value export in failing TRX.
using System.Net;
using System.Net.Http.Json;
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using OpenSource1.AmpliacionTests.TestInfrastructure;
using S=ClienteApp::OpenSource1.Cliente.Security;
namespace OpenSource1.AmpliacionTests;

[Collection("AmpliacionSerial")]
public sealed class ClientePagesTests
{
    [Fact]
    public async Task LoginLogoutCsrfBeforeEffects()
    {
        using var f=new ClienteFactory();using var c=f.Client();
        foreach(var token in new[]{"","invalid"})
        {
            using var r=await c.PostAsync("/cliente/acceso",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=token,["UserNameOrEmail"]="reader",["Password"]=f.Password}));
            Assert.Equal(HttpStatusCode.BadRequest,r.StatusCode);
        }
        Assert.Equal(0,f.LoginCalls);
        var(_,login)=await f.Login(c);using(login){Assert.Equal(HttpStatusCode.Redirect,login.StatusCode);Assert.Equal("/cliente/",login.Headers.Location!.OriginalString);}
        using var page=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.OK,page.StatusCode);
        using var bad=await c.PostAsync("/cliente/salir",new FormUrlEncodedContent(new Dictionary<string,string>()));Assert.Equal(HttpStatusCode.BadRequest,bad.StatusCode);
        var before=f.MeCalls;f.MeStatus=503;
        using var logout=await c.PostAsync("/cliente/salir",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=ClienteFactory.Csrf(await page.Content.ReadAsStringAsync())}));
        Assert.Equal(HttpStatusCode.Redirect,logout.StatusCode);Assert.Equal(before,f.MeCalls);
        Assert.False(logout.Headers.Contains("Clear-Site-Data"));
        Assert.True(logout.Headers.GetValues("Set-Cookie").All(x=>x.StartsWith("AxionERP.Cliente.",StringComparison.Ordinal)));
        using var after=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Redirect,after.StatusCode);Assert.Equal(before,f.MeCalls);
    }

    [Theory]
    [InlineData("Administrador")][InlineData("Supervisor")][InlineData("Ejecutor")][InlineData("Vendedor")]
    public async Task CurrentConsultRolesNotTicketRoles(string role)
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){Assert.Equal(HttpStatusCode.Redirect,login.StatusCode);
            f.Roles=[role];using var catalog=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.OK,catalog.StatusCode);
            using var product=await c.GetAsync("/cliente/productos/"+ClienteHttpTests.ProductId+"?returnUrl=%2Fcliente%2F%3Fnombre%3DA");Assert.Equal(HttpStatusCode.OK,product.StatusCode);
            Assert.Equal(2,f.MeCalls);Assert.Equal(2,f.ProductCalls);
            var html=await product.Content.ReadAsStringAsync();Has("Producto propio",html);Has("/cliente/?nombre=A",html);Lacks("Costo",html);
            f.Roles=["SinConsulta"];using var denied=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Forbidden,denied.StatusCode);Assert.Equal(2,f.ProductCalls);
            Has("Sin permiso de consulta",await denied.Content.ReadAsStringAsync());
            f.Roles=[role];using var recovered=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.OK,recovered.StatusCode);
        }
    }

    [Theory]
    [InlineData(401)][InlineData(500)][InlineData(503)]
    public async Task IdentityFailuresNeverFetchProtectedData(int status)
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){f.MeStatus=status;
            using var r=await c.GetAsync("/cliente/?nombre=keep");Assert.Equal(status==401?HttpStatusCode.Redirect:HttpStatusCode.ServiceUnavailable,r.StatusCode);Assert.Equal(0,f.ProductCalls);
            f.MeStatus=200;using var again=await c.GetAsync("/cliente/");Assert.Equal(status==401?HttpStatusCode.Redirect:HttpStatusCode.OK,again.StatusCode);
        }
    }

    [Fact]
    public async Task IdentityMismatchRestartAndAbsoluteExpiryRequireRelogin()
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){f.MeUserId="B";using var mismatch=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Redirect,mismatch.StatusCode);Assert.Equal(0,f.ProductCalls);}
        using var g=new ClienteFactory();var(d,second)=await g.Login();using(d)using(second){g.Clock.Advance(TimeSpan.FromMinutes(30));using var expired=await d.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Redirect,expired.StatusCode);Assert.Equal(0,g.MeCalls);}
        using var h=new ClienteFactory();var(e,third)=await h.Login();using(e)using(third){var ticket=Decode(h,third);h.Services.GetRequiredService<S.ClienteSessionVault>().Remove(ticket.Principal.FindFirst("cliente_handle")!.Value,"A");using var missing=await e.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Redirect,missing.StatusCode);Assert.Equal(0,h.MeCalls);}
    }

    [Fact]
    public async Task EmptyCurrentIdentityInvalidatesRatherThanServiceSuccess()
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){Assert.Equal(HttpStatusCode.Redirect,login.StatusCode);f.MeUserId="";using var response=await c.GetAsync("/cliente/");Assert.Equal(1,f.MeCalls);Assert.Equal(HttpStatusCode.Redirect,response.StatusCode);Assert.Equal(0,f.ProductCalls);}
    }

    [Fact]
    public async Task BrowserTicketContainsNoJwt()
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){Assert.Equal(HttpStatusCode.Redirect,login.StatusCode);
            var ticket=Decode(f,login);Assert.Equal(2,ticket.Principal.Claims.Count());
            Assert.True(ticket.Principal.FindFirst(ClaimTypes.NameIdentifier)?.Value=="A");
            Assert.True(ticket.Principal.Claims.All(x=>!x.Value.Contains(f.Token)&&!x.Value.Contains(f.Password)));
            Assert.True(ticket.Properties.Items.All(x=>!(x.Value??"").Contains(f.Token)&&!(x.Value??"").Contains(f.Password)));
            Assert.True(!ticket.Properties.GetTokens().Any());
            Assert.True(ticket.Properties.ExpiresUtc<=f.Clock.GetUtcNow().AddMinutes(30));
            var options=f.Services.GetRequiredService<IOptionsMonitor<CookieAuthenticationOptions>>().Get("AxionERP.Cliente");Assert.False(options.SlidingExpiration);
            Assert.True(login.Headers.GetValues("Set-Cookie").Where(x=>x.StartsWith("AxionERP.Cliente.Auth=")).All(x=>CookieSafe(x)));
            using var page=await c.GetAsync("/cliente/");var html=await page.Content.ReadAsStringAsync();Assert.True(!html.Contains(f.Token)&&!html.Contains(f.Password));
            Assert.False(page.Headers.Contains("Clear-Site-Data"));Has("no-store",page.Headers.CacheControl!.ToString());
            Lacks("blazor",html,StringComparison.OrdinalIgnoreCase);Lacks("private-not-presented",html);
        }
    }
    // Never include HTML (CSRF), cookie, ticket or credential-bearing values in xUnit/TRX failures.
    private static void Has(string expected,string actual)=>Assert.True(actual.Contains(expected,StringComparison.Ordinal));
    private static void Lacks(string expected,string actual,StringComparison comparison=StringComparison.Ordinal)=>Assert.False(actual.Contains(expected,comparison));
    private static bool CookieSafe(string value)
    {
        var attributes=value.Split(';').Select(x=>x.Trim()).ToArray();
        return attributes.Contains("path=/cliente",StringComparer.OrdinalIgnoreCase)&&attributes.Contains("secure",StringComparer.OrdinalIgnoreCase)&&attributes.Contains("httponly",StringComparer.OrdinalIgnoreCase)&&attributes.Contains("samesite=lax",StringComparer.OrdinalIgnoreCase)&&!attributes.Any(x=>x.StartsWith("domain=",StringComparison.OrdinalIgnoreCase));
    }
    private static Microsoft.AspNetCore.Authentication.AuthenticationTicket Decode(ClienteFactory f,HttpResponseMessage response)
    {
        var cookie=response.Headers.GetValues("Set-Cookie").Single(x=>x.StartsWith("AxionERP.Cliente.Auth="));
        var value=cookie.Split(';')[0]["AxionERP.Cliente.Auth=".Length..];
        return f.Services.GetRequiredService<IOptionsMonitor<CookieAuthenticationOptions>>().Get("AxionERP.Cliente").TicketDataFormat.Unprotect(value)??throw new InvalidOperationException("Ticket must decrypt in owned memory");
    }

    [Fact]
    public async Task IngressRejectsForeignPeerHostOriginAndPrefixBeforeEffects()
    {
        using var f=new ClienteFactory();using var c=f.Client();
        foreach(var path in new[]{"/clientes","/clientex","/","/cliente/cliente/acceso","/CLIENTE","/CLIENTE/acceso","/cliente//acceso"}){using var r=await c.GetAsync(path);Assert.Equal(HttpStatusCode.NotFound,r.StatusCode);}
        foreach(var variant in new[]{"peer","host","origin","proto","prefix"})
        {
            using var message=new HttpRequestMessage(HttpMethod.Get,"/cliente/acceso");
            if(variant=="peer")message.Headers.Add("X-Test-Peer","10.247.139.3");
            if(variant=="host")message.Headers.Host="other.invalid:18443";
            if(variant=="origin")message.Headers.Add("Origin","https://other.invalid");
            if(variant=="proto")message.Headers.Add("X-Forwarded-Proto","http");
            if(variant=="prefix")message.Headers.Add("X-Forwarded-Prefix","/cliente");
            using var r=await c.SendAsync(message);Assert.Equal(HttpStatusCode.BadRequest,r.StatusCode);
        }
        Assert.Equal(0,f.LoginCalls);using var canonical=await c.GetAsync("/cliente");Assert.Equal(HttpStatusCode.PermanentRedirect,canonical.StatusCode);Assert.Equal("/cliente/",canonical.Headers.Location!.OriginalString);
        using var access=await c.GetAsync("/cliente/acceso");Assert.Equal(HttpStatusCode.OK,access.StatusCode);var html=await access.Content.ReadAsStringAsync();Has("action=\"/cliente/acceso\"",html);Lacks("/cliente/cliente/",html);
        var antiforgery=access.Headers.GetValues("Set-Cookie").Where(x=>x.StartsWith("AxionERP.Cliente.Antiforgery=")).ToArray();var antiforgeryCount=antiforgery.Length;Assert.Equal(1,antiforgeryCount);Assert.True(antiforgery.All(CookieSafe));
        using var css=await c.GetAsync("/cliente/cliente.css");Assert.Equal(HttpStatusCode.OK,css.StatusCode);
        foreach(var weight in new[]{400,500,600,700,800}){using var font=await c.GetAsync($"/cliente/vendor/fonts/inter-latin-{weight}-normal.woff2");Assert.Equal(HttpStatusCode.OK,font.StatusCode);Assert.True((await font.Content.ReadAsByteArrayAsync()).Length>10000);}
        using var license=await c.GetAsync("/cliente/vendor/licenses/Inter-OFL.txt");Assert.Equal(HttpStatusCode.OK,license.StatusCode);Has("SIL OPEN FONT LICENSE",await license.Content.ReadAsStringAsync());
        Assert.Equal(0,f.MeCalls);Assert.Equal(0,f.ProductCalls);
    }

    [Fact]
    public async Task RestartDecryptsTicketButMissingVaultForcesReloginAndActivityDoesNotExtendExpiry()
    {
        using var first=new ClienteFactory();var(c,login)=await first.Login();using(c)using(login){
            first.Clock.Advance(TimeSpan.FromMinutes(29));using var active=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.OK,active.StatusCode);
            Assert.False(active.Headers.TryGetValues("Set-Cookie",out var renewed)&&renewed.Any(x=>x.StartsWith("AxionERP.Cliente.Auth=")));
            first.Clock.Advance(TimeSpan.FromMinutes(1));using var expired=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.Redirect,expired.StatusCode);
            using var restart=new ClienteFactory{KeysPath=first.KeysPath};using var d=restart.Client();
            var ticket=Decode(restart,login);Assert.True(ticket.Principal.FindFirst(ClaimTypes.NameIdentifier)?.Value=="A");
            using var request=new HttpRequestMessage(HttpMethod.Get,"/cliente/");request.Headers.Add("Cookie",login.Headers.GetValues("Set-Cookie").Single(x=>x.StartsWith("AxionERP.Cliente.Auth=")).Split(';')[0]);
            using var missing=await d.SendAsync(request);Assert.Equal(HttpStatusCode.Redirect,missing.StatusCode);Assert.Equal(0,restart.MeCalls);Assert.Equal(0,restart.ProductCalls);
            Assert.True(first.Services.GetRequiredService<IOptions<Microsoft.AspNetCore.DataProtection.DataProtectionOptions>>().Value.ApplicationDiscriminator=="AxionERP.Cliente");
        }
    }

    [Theory]
    [InlineData(400)][InlineData(401)][InlineData(403)][InlineData(503)]
    public async Task ProductDenialsDoNotLeakOrLoseFilters(int status)
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){
            f.ProductStatus=status;using var response=await c.GetAsync("/cliente/?nombre=preserved");
            Assert.Equal(status==401?302:status,(int)response.StatusCode);var html=await response.Content.ReadAsStringAsync();Lacks("Producto propio",html);
            if(status==401){Has("returnUrl=",response.Headers.Location!.OriginalString);Assert.True(response.Headers.GetValues("Set-Cookie").Any(x=>x.StartsWith("AxionERP.Cliente.Auth=")));}
            else Has("preserved",html);
            f.ProductStatus=200;using var recovery=await c.GetAsync("/cliente/");Assert.Equal(status==401?302:200,(int)recovery.StatusCode);
        }
    }

    [Fact]
    public async Task LoginRejectsMissingCredentialsAndNonFormBeforeApiEffects()
    {
        using var f=new ClienteFactory();using var c=f.Client();
        using var page=await c.GetAsync("/cliente/acceso");var csrf=ClienteFactory.Csrf(await page.Content.ReadAsStringAsync());
        using var empty=await c.PostAsync("/cliente/acceso",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=csrf,["UserNameOrEmail"]="reader",["Password"]=""}));Assert.Equal(HttpStatusCode.BadRequest,empty.StatusCode);Assert.Equal(0,f.LoginCalls);
        using var request=new HttpRequestMessage(HttpMethod.Post,"/cliente/acceso"){Content=new StringContent("{}",System.Text.Encoding.UTF8,"application/json")};request.Headers.Add("RequestVerificationToken",csrf);
        using var nonForm=await c.SendAsync(request);Assert.Equal(HttpStatusCode.BadRequest,nonForm.StatusCode);Assert.Equal(0,f.LoginCalls);
    }

    [Fact]
    public async Task LoginRotationConflictReturns409WithoutCookieAndOldHandleCannotAuthorize()
    {
        using var f=new ClienteFactory();var(c,first)=await f.Login();using(c)using(first){
            var old=Decode(f,first);var handle=old.Principal.FindFirst("cliente_handle")!.Value;
            using var access=await c.GetAsync("/cliente/acceso");var csrf=ClienteFactory.Csrf(await access.Content.ReadAsStringAsync());
            var arrivals=0;var both=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var release=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            f.Override=async(r,ct)=>{
                Assert.True(r.RequestUri!.AbsolutePath=="/api/auth/login");
                var input=await r.Content!.ReadFromJsonAsync<OpenSource1.Application.Services.Auth.Dtos.LoginRequest>(ct);
                if(Interlocked.Increment(ref arrivals)==2)both.TrySetResult();await release.Task.WaitAsync(ct);
                return new(HttpStatusCode.OK){Content=System.Net.Http.Json.JsonContent.Create(new OpenSource1.Application.Services.Auth.Dtos.AuthResponse(input!.UserNameOrEmail,"reader@invalid","Reader",["Administrador"],[],f.Token,f.Clock.GetUtcNow().AddMinutes(20)))};
            };
            FormUrlEncodedContent Form(string user)=>new(new Dictionary<string,string>{["__RequestVerificationToken"]=csrf,["UserNameOrEmail"]=user,["Password"]=f.Password,["oldHandle"]="untrusted-form-value"});
            var left=c.PostAsync("/cliente/acceso",Form("B"));var right=c.PostAsync("/cliente/acceso",Form("C"));
            await both.Task.WaitAsync(TimeSpan.FromSeconds(5));release.SetResult();var results=await Task.WhenAll(left,right);
            try {
                Assert.Equal(1,results.Count(x=>x.StatusCode==HttpStatusCode.Redirect));Assert.Equal(1,results.Count(x=>(int)x.StatusCode==409));var conflict=results.Single(x=>(int)x.StatusCode==409);
                Assert.False(conflict.Headers.TryGetValues("Set-Cookie",out var cookies)&&cookies.Any(x=>x.StartsWith("AxionERP.Cliente.Auth=")));
                var winner=Decode(f,results.Single(x=>x.StatusCode==HttpStatusCode.Redirect));var user=winner.Principal.FindFirst(ClaimTypes.NameIdentifier)!.Value;
                var vault=f.Services.GetRequiredService<S.ClienteSessionVault>();Assert.False(vault.TryGet(handle,"A",out _));
                var entries=typeof(S.ClienteSessionVault).GetFields(System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).Single(x=>x.FieldType==typeof(Dictionary<string,S.ClienteSession>)).GetValue(vault);
                var count=((System.Collections.IDictionary)entries!).Count;Assert.Equal(1,count);
                Assert.True(vault.TryGet(winner.Principal.FindFirst("cliente_handle")!.Value,user,out var stored));Assert.True(stored!.AccessToken==f.Token);
                Assert.False(vault.TryGet(winner.Principal.FindFirst("cliente_handle")!.Value,user=="B"?"C":"B",out _));
            } finally{foreach(var result in results)result.Dispose();}
        }
    }

    [Fact]
    public async Task LogoutDuringCurrentIdentityReadNeverFetchesProducts()
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){
            using var access=await c.GetAsync("/cliente/acceso");var csrf=ClienteFactory.Csrf(await access.Content.ReadAsStringAsync());
            var started=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);var release=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            f.Override=async(r,ct)=>{Assert.True(r.RequestUri!.AbsolutePath=="/api/auth/me");started.SetResult();await release.Task.WaitAsync(ct);return new(HttpStatusCode.OK){Content=System.Net.Http.Json.JsonContent.Create(new OpenSource1.Application.Services.Auth.Dtos.CurrentUserResponse("A","reader","reader@invalid",null,["Administrador"],[]))};};
            var pending=c.GetAsync("/cliente/");await started.Task.WaitAsync(TimeSpan.FromSeconds(5));
            using var logout=await c.PostAsync("/cliente/salir",new FormUrlEncodedContent(new Dictionary<string,string>{["__RequestVerificationToken"]=csrf}));Assert.Equal(HttpStatusCode.Redirect,logout.StatusCode);
            release.SetResult();using var response=await pending;Assert.Equal(HttpStatusCode.Redirect,response.StatusCode);Assert.Equal(0,f.ProductCalls);
        }
    }

    [Fact]
    public async Task TicketEmissionFailureRemovesNewVaultEntry()
    {
        using var f=new ClienteFactory{FailTicket=true};using var c=f.Client();
        var vault=f.Services.GetRequiredService<S.ClienteSessionVault>();
        for(var i=0;i<9999;i++)vault.Rotate(null,"occupied"+i,f.Token,f.Clock.GetUtcNow().AddHours(1));
        var(_,login)=await f.Login(c);using(login){Assert.Equal(HttpStatusCode.ServiceUnavailable,login.StatusCode);Assert.False(login.Headers.TryGetValues("Set-Cookie",out var cookies)&&cookies.Any(x=>x.StartsWith("AxionERP.Cliente.Auth=")));}
        Assert.NotNull(vault.Rotate(null,"room-after-failure",f.Token,f.Clock.GetUtcNow().AddHours(1)));
        Assert.Throws<S.ClienteVaultFullException>(()=>vault.Rotate(null,"full",f.Token,f.Clock.GetUtcNow().AddHours(1)));
        f.FailTicket=false;var(_,full)=await f.Login(c);using(full){Assert.Equal(HttpStatusCode.ServiceUnavailable,full.StatusCode);Assert.Equal(2,f.LoginCalls);Assert.False(full.Headers.TryGetValues("Set-Cookie",out var headers)&&headers.Any(x=>x.StartsWith("AxionERP.Cliente.Auth=")));}
    }

    [Fact]
    public async Task CatalogBindingPagingAndReturnLinksUseRealQueryState()
    {
        using var f=new ClienteFactory();var(c,login)=await f.Login();using(c)using(login){
            string uri="";f.Override=(r,ct)=>{
                if(r.RequestUri!.AbsolutePath=="/api/auth/me")return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=System.Net.Http.Json.JsonContent.Create(new OpenSource1.Application.Services.Auth.Dtos.CurrentUserResponse("A","reader","reader@invalid",null,["Vendedor"],[]))});
                uri=r.RequestUri.PathAndQuery;
                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new StringContent("{\"items\":["+ClienteHttpTests.ProductJson+"],\"pagina\":2,\"tamanoPagina\":20,\"total\":41,\"totalPaginas\":3}",System.Text.Encoding.UTF8,"application/json")});
            };
            using var page=await c.GetAsync("/cliente/?nombre=A%20%26%20B&pagina=2&stockState=with&ordenarPor=Nombre&descendente=true");Assert.Equal(HttpStatusCode.OK,page.StatusCode);
            var html=WebUtility.HtmlDecode(await page.Content.ReadAsStringAsync());
            Has("nombre=A%20%26%20B",uri);Has("pagina=2",uri);Has("stockState=with",uri);
            Has("name=\"nombre\" value=\"A & B\"",html);Has("pagina=1",html);Has("pagina=3",html);Has("returnUrl=",html);
            using var invalid=await c.GetAsync("/cliente/?pagina=bad");Assert.Equal(HttpStatusCode.BadRequest,invalid.StatusCode);
            f.Override=(r,ct)=>Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=r.RequestUri!.AbsolutePath=="/api/auth/me"?System.Net.Http.Json.JsonContent.Create(new OpenSource1.Application.Services.Auth.Dtos.CurrentUserResponse("A","reader","reader@invalid",null,["Vendedor"],[])):System.Net.Http.Json.JsonContent.Create(new{items=Array.Empty<object>(),pagina=1,tamanoPagina=200,total=0,totalPaginas=0})});
            using var sized=await c.GetAsync("/cliente/?tamanoPagina=200");Assert.Equal(HttpStatusCode.OK,sized.StatusCode);
            var sizedHtml=await sized.Content.ReadAsStringAsync();Assert.True(System.Text.RegularExpressions.Regex.Matches(sizedHtml,"<option[^>]+>").Any(x=>x.Value.Contains("value=\"200\"")&&x.Value.Contains("selected")));
        }
    }

    [Fact]
    public async Task MappedTrustedPeerWorksAndContradictoryIngressFailsClosed()
    {
        using(var f=new ClienteFactory())using(var c=f.Client()){
            using var request=new HttpRequestMessage(HttpMethod.Get,"/cliente/acceso");request.Headers.Add("X-Test-Peer","::ffff:10.247.139.2");
            using var response=await c.SendAsync(request);Assert.Equal(HttpStatusCode.OK,response.StatusCode);
        }
        foreach(var scenario in new[]{"both","neither","missing","http","pathbase","published-local","peer-any"})
        {
            using var f=new ClienteFactory();
            if(scenario=="both")f.PublishedSetting="true";if(scenario=="neither")f.LocalSetting="false";if(scenario=="missing")f.LocalSetting="";
            if(scenario=="http")f.PublicOrigin="http://localhost:18443/";if(scenario=="pathbase")f.PublicOrigin="https://localhost:18443/cliente/";
            if(scenario=="published-local"){f.LocalSetting="false";f.PublishedSetting="true";}if(scenario=="peer-any")f.Peer="0.0.0.0";
            Assert.Throws<InvalidOperationException>(()=>f.Client());
        }
    }

    [Theory]
    [InlineData("Production")][InlineData("Development")]
    public async Task ErrorsAndValidationRemainLocalSafe(string environment)
    {
        using var f=new ClienteFactory{RuntimeEnvironment=environment};var(c,login)=await f.Login();using(c)using(login){f.ProductStatus=404;using var missing=await c.GetAsync("/cliente/productos/"+ClienteHttpTests.ProductId);Assert.Equal(HttpStatusCode.NotFound,missing.StatusCode);Has("Producto no encontrado",await missing.Content.ReadAsStringAsync());
            using var invalid=await c.GetAsync("/cliente/productos/not-a-guid");Assert.Equal(HttpStatusCode.NotFound,invalid.StatusCode);Has("Página no encontrada",await invalid.Content.ReadAsStringAsync());
            f.ProductStatus=200;f.CatalogJson="{\"items\":[],\"pagina\":1,\"tamanoPagina\":20,\"total\":0,\"totalPaginas\":0}";using var empty=await c.GetAsync("/cliente/?nombre=missing");Assert.Equal(HttpStatusCode.OK,empty.StatusCode);Has("Sin coincidencias",await empty.Content.ReadAsStringAsync());
            f.CatalogJson="{}";using var malformed=await c.GetAsync("/cliente/?nombre=keep");Assert.Equal(HttpStatusCode.ServiceUnavailable,malformed.StatusCode);var html=await malformed.Content.ReadAsStringAsync();Has("Servicio no disponible",html);Has("keep",html);Lacks("Sin coincidencias",html);
            f.Override=(_,_)=>throw new InvalidOperationException("private-diagnostic");using var error=await c.GetAsync("/cliente/");Assert.Equal(HttpStatusCode.ServiceUnavailable,error.StatusCode);Lacks("private-diagnostic",await error.Content.ReadAsStringAsync());
        }
    }
}
