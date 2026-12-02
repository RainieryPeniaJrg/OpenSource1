/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Http;
using System.Net;
using System.Text.Json;
using System.Text.RegularExpressions;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class NotificacionesBffTests
{
    [Theory]
    [InlineData("GET","/notificaciones/resumen/extra")]
    [InlineData("GET","/notificaciones/resumen/")]
    [InlineData("GET","/Notificaciones/resumen")]
    [InlineData("POST","/notificaciones/resumen")]
    public async Task CookieConfiguratorPreservesPriorCallbacksOutsideExactGet(string method,string path)
    {
        var options=new CookieAuthenticationOptions();var login=0;var denied=0;
        options.Events.OnRedirectToLogin=ctx=>{login++;ctx.Response.StatusCode=307;return Task.CompletedTask;};
        options.Events.OnRedirectToAccessDenied=ctx=>{denied++;ctx.Response.StatusCode=308;return Task.CompletedTask;};
        BlazorApp::OpenSource1.Blazor.Security.NotificacionesJsonBoundary.ConfigureCookieRedirects(options);
        var http=new DefaultHttpContext();http.Request.Method=method;http.Request.Path=path;
        var ctx=new RedirectContext<CookieAuthenticationOptions>(http,new AuthenticationScheme("Cookies",null,typeof(CookieAuthenticationHandler)),options,new AuthenticationProperties(),"/custom-login");
        await options.Events.OnRedirectToLogin(ctx);Assert.Equal(1,login);Assert.Equal(307,http.Response.StatusCode);
        await options.Events.OnRedirectToAccessDenied(ctx);Assert.Equal(1,denied);Assert.Equal(308,http.Response.StatusCode);
    }
    [Theory][InlineData("all",true)][InlineData("one",true)][InlineData("all",false)][InlineData("one",false)]
    public async Task PostAuthorizationDenialNeverCallsApi(string operation,bool signed)
    {
        using var f=new BlazorFactory();using var c=signed?await f.Signed("Ejecutor"):f.Client();var token=await Token(c);
        using var r=await c.PostAsync(operation=="all"?"/notificaciones/leidas":$"/notificaciones/{BlazorFactory.Event}/leida",Form(token));
        // Manual SSR posts retain the original cookie redirects; only the exact summary GET opts out.
        Assert.Equal(302,(int)r.StatusCode);
        Assert.StartsWith(signed?"/access-denied":"/account/login",r.Headers.Location!.AbsolutePath);
        Assert.Equal(0,f.Calls);
        if(signed) {using var state=await c.GetAsync("/__t2/state");Assert.True(JsonDocument.Parse(await state.Content.ReadAsStringAsync()).RootElement.GetProperty("hasToken").GetBoolean());}
    }
    [Theory][InlineData("feed")][InlineData("summary")][InlineData("one")][InlineData("all")]
    public async Task SupervisorCanUseEverySurface(string surface)
    {
        using var f=new BlazorFactory();using var c=await f.Signed("Supervisor");
        if(surface is "feed" or "summary")
        {
            using var r=await c.GetAsync(surface=="feed"?"/notificaciones":"/notificaciones/resumen");Assert.Equal(200,(int)r.StatusCode);
            var body=WebUtility.HtmlDecode(await r.Content.ReadAsStringAsync());Assert.Contains(surface=="feed"?"FV & #7":"\"noLeidas\":7",body);
        }
        else
        {
            var token=await Token(c);var before=f.Calls;
            using var r=await c.PostAsync(surface=="all"?"/notificaciones/leidas":$"/notificaciones/{BlazorFactory.Event}/leida",Form(token));
            Assert.Equal(303,(int)r.StatusCode);Assert.Single(f.Requests.Skip(before));
        }
    }
    [Fact]
    public async Task EmptyFeedStillShowsGlobalNoJsScope()
    {
        using var f=new BlazorFactory();using var c=await f.Signed();
        f.Reply=(r,_)=>Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=r.RequestUri!.AbsolutePath.EndsWith("/resumen")
            ? System.Net.Http.Json.JsonContent.Create(new {noLeidas=0})
            : System.Net.Http.Json.JsonContent.Create(new {items=Array.Empty<object>(),pagina=1,tamanoPagina=20,total=0,totalPaginas=0})});
        using var response=await c.GetAsync("/notificaciones?soloNoLeidas=true");Assert.Equal(200,(int)response.StatusCode);
        var html=WebUtility.HtmlDecode(await response.Content.ReadAsStringAsync());
        Assert.Contains("No hay notificaciones con este filtro.",html);Assert.Contains("Marcar todas las recibidas hasta ahora",html);
        Assert.DoesNotContain("data-ax-notificacion=",html);Assert.Contains("action=\"/notificaciones/leidas\"",html);
    }
    [Fact]
    public async Task SummaryCallerCancellationReachesUpstream()
    {
        using var f=new BlazorFactory();using var c=await f.Signed();
        var started=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var cancelled=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        f.Reply=async(_,ct)=>{started.SetResult();try {await Task.Delay(Timeout.Infinite,ct);}catch(OperationCanceledException){cancelled.SetResult();throw;}return new(HttpStatusCode.OK);};
        using var abort=new CancellationTokenSource();var pending=c.GetAsync("/notificaciones/resumen",abort.Token);
        await started.Task.WaitAsync(TimeSpan.FromSeconds(5));abort.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(()=>pending);
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(5));
    }

    private static async Task<JsonElement> JsonError(HttpResponseMessage r,int status,string code)
    {
        Assert.Equal(status,(int)r.StatusCode);
        Assert.Equal("application/json",r.Content.Headers.ContentType?.MediaType);
        Assert.True(r.Headers.CacheControl?.NoStore);
        Assert.Null(r.Headers.Location);
        var text=await r.Content.ReadAsStringAsync();
        Assert.DoesNotContain("<html",text,StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("noLeidas",text); Assert.DoesNotContain("999",text); Assert.DoesNotContain("not-for-browser",text);
        var root=JsonDocument.Parse(text).RootElement.Clone();
        Assert.Equal(status,root.GetProperty("status").GetInt32()); Assert.Equal(code,root.GetProperty("code").GetString());
        return root;
    }
    [Theory]
    [InlineData("anonymous",401,"sesion_no_valida")]
    [InlineData("foreign",401,"sesion_no_valida")]
    [InlineData("role",403,"acceso_denegado")]
    [InlineData("stale401",401,"sesion_no_valida")]
    [InlineData("stale403",403,"acceso_denegado")]
    [InlineData("stale503",503,"servicio_no_disponible")]
    public async Task SummaryErrorsStayJsonAndWithdrawCount(string scenario,int status,string code)
    {
        using var f=new BlazorFactory(); using var c=scenario is "anonymous" or "foreign" ? f.Client() : await f.Signed(scenario=="role"?"Ejecutor":"Administrador");
        if(scenario=="foreign") c.DefaultRequestHeaders.Add("Cookie","AxionERP.Cliente.Auth=foreign");
        if(scenario.StartsWith("stale"))
        {
            using var good=await c.GetAsync("/notificaciones/resumen"); Assert.Equal(200,(int)good.StatusCode);
            f.UpstreamStatus=status;
        }
        c.DefaultRequestHeaders.Accept.ParseAdd("text/html");
        using var r=await c.GetAsync("/notificaciones/resumen"); await JsonError(r,status,code);
        if(scenario=="stale401")
        {
            Assert.Contains(r.Headers.GetValues("Set-Cookie"),v=>v.StartsWith("OpenSource1.Auth=;") );
            using var state=await c.GetAsync("/__t2/state"); Assert.False(JsonDocument.Parse(await state.Content.ReadAsStringAsync()).RootElement.GetProperty("hasToken").GetBoolean());
        }
        if(scenario=="stale403") Assert.False(r.Headers.TryGetValues("Set-Cookie",out var cookies)&&cookies.Any(v=>v.StartsWith("OpenSource1.Auth=;")));
    }
    [Theory][InlineData(0)][InlineData(7)][InlineData(2147483648)]
    public async Task SummarySuccessOnlyFromAuthorizedApi(long count)
    {
        using var f=new BlazorFactory{Count=count}; using var c=await f.Signed();
        using var r=await c.GetAsync("/notificaciones/resumen"); Assert.Equal(200,(int)r.StatusCode);
        Assert.Equal(count,JsonDocument.Parse(await r.Content.ReadAsStringAsync()).RootElement.GetProperty("noLeidas").GetInt64());
        Assert.True(r.Headers.CacheControl?.NoStore); Assert.All(f.Requests,q=>Assert.True(q.Bearer));
    }
    [Theory][InlineData("transport",503,"servicio_no_disponible")][InlineData("unexpected",500,"error_local")][InlineData("malformed",502,"respuesta_no_valida")][InlineData("negative",502,"respuesta_no_valida")]
    public async Task SummaryFailuresAreSafeAndDistinct(string kind,int status,string code)
    {
        using var f=new BlazorFactory(); using var c=await f.Signed();
        f.Reply=(_,_)=> kind switch
        {
            "transport"=>throw new HttpRequestException("private-diagnostic"),
            "unexpected"=>throw new InvalidOperationException("private-diagnostic"),
            "negative"=>Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new StringContent("{\"noLeidas\":-1}",System.Text.Encoding.UTF8,"application/json")}),
            _=>Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new StringContent("invalid-json")})
        };
        using var r=await c.GetAsync("/notificaciones/resumen"); await JsonError(r,status,code);
        Assert.DoesNotContain("private-diagnostic",await r.Content.ReadAsStringAsync());
    }
    [Fact]
    public async Task NormalErpPagesKeepRedirectAndStatusPages()
    {
        using var f=new BlazorFactory(); using var c=f.Client();
        using var r=await c.GetAsync("/admin/users"); Assert.Equal(HttpStatusCode.Found,r.StatusCode); Assert.Contains("/account/login",r.Headers.Location!.ToString());
        using var absent=await c.GetAsync("/t2-not-existing"); Assert.Equal(404,(int)absent.StatusCode); Assert.Contains("text/html",absent.Content.Headers.ContentType?.ToString());
        using var near=await c.GetAsync("/notificaciones/resumen/extra"); Assert.Equal(404,(int)near.StatusCode); Assert.Contains("text/html",near.Content.Headers.ContentType?.ToString());
    }
    private static async Task<string> Token(HttpClient c)
    {
        using var r=await c.GetAsync("/account/login"); var html=await r.Content.ReadAsStringAsync();
        var m=Regex.Match(html,"name=\"__RequestVerificationToken\"[^>]*value=\"([^\"]+)\"");
        Assert.True(m.Success,"Existing login form must supply CSRF token"); return WebUtility.HtmlDecode(m.Groups[1].Value);
    }
    private static FormUrlEncodedContent Form(string? token,string page="2",string unread="true") => new(new Dictionary<string,string> { ["__RequestVerificationToken"]=token??"",["pagina"]=page,["soloNoLeidas"]=unread });
    [Theory][InlineData("all","missing")][InlineData("all","invalid")][InlineData("one","missing")][InlineData("one","invalid")]
    public async Task ManualPostsRejectCsrfBeforeApi(string operation,string csrf)
    {
        using var f=new BlazorFactory(); using var c=await f.Signed();
        using var r=await c.PostAsync(operation=="all"?"/notificaciones/leidas":$"/notificaciones/{BlazorFactory.Event}/leida",Form(csrf=="invalid"?"wrong":null));
        Assert.Equal(400,(int)r.StatusCode); Assert.Equal(0,f.Calls);
    }
    [Theory][InlineData("all")][InlineData("one")]
    public async Task ValidPostsCallApiOnceAndPreserveFilter(string operation)
    {
        using var f=new BlazorFactory(); using var c=await f.Signed(); var token=await Token(c); var before=f.Calls;
        using var r=await c.PostAsync(operation=="all"?"/notificaciones/leidas":$"/notificaciones/{BlazorFactory.Event}/leida",Form(token));
        Assert.Equal(303,(int)r.StatusCode); Assert.Equal("/notificaciones?pagina=2&soloNoLeidas=true&estado=leida",r.Headers.Location?.OriginalString);
        var q=Assert.Single(f.Requests.Skip(before)); Assert.Equal("POST",q.Method); Assert.True(q.Bearer);
        Assert.Equal(operation=="all"?"/api/notificaciones/leidas":$"/api/notificaciones/{BlazorFactory.Event}/leida",q.Uri);
    }
    [Theory][InlineData("not-a-guid")][InlineData("00000000-0000-0000-0000-000000000000")]
    public async Task InvalidIdNeverCallsApi(string id)
    {
        using var f=new BlazorFactory(); using var c=await f.Signed(); var token=await Token(c); var before=f.Calls;
        using var r=await c.PostAsync($"/notificaciones/{id}/leida",Form(token)); Assert.Equal(400,(int)r.StatusCode); Assert.Equal(before,f.Calls);
    }
    [Fact]
    public async Task GetNeverMarks()
    {
        using var f=new BlazorFactory(); using var c=await f.Signed();
        using var r=await c.GetAsync($"/notificaciones/{BlazorFactory.Event}/leida"); Assert.NotEqual(200,(int)r.StatusCode); Assert.DoesNotContain(f.Requests,q=>q.Method=="POST");
        using var page=await c.GetAsync("/notificaciones?pagina=2&soloNoLeidas=true"); Assert.Equal(200,(int)page.StatusCode); Assert.DoesNotContain(f.Requests,q=>q.Method=="POST");
        Assert.Contains(f.Requests,q=>q.Uri=="/api/notificaciones?pagina=2&tamanoPagina=20&soloNoLeidas=true");
    }
    [Theory][InlineData(401)][InlineData(403)][InlineData(503)]
    public async Task PostFailureIsUsefulAndForbiddenDoesNotSignOutErp(int status)
    {
        using var f=new BlazorFactory(); using var c=await f.Signed(); var token=await Token(c); f.UpstreamStatus=status;
        using var r=await c.PostAsync("/notificaciones/leidas",Form(token)); Assert.Equal(303,(int)r.StatusCode);
        Assert.Contains("estado="+(status==401?"sesion_no_valida":status==403?"acceso_denegado":"servicio_no_disponible"),r.Headers.Location?.OriginalString);
        using var state=await c.GetAsync("/__t2/state"); Assert.Equal(status!=401,JsonDocument.Parse(await state.Content.ReadAsStringAsync()).RootElement.GetProperty("hasToken").GetBoolean());
    }
    [Fact]
    public async Task GlobalLabelAndNoJsForms()
    {
        using var f=new BlazorFactory(); using var c=await f.Signed(); using var r=await c.GetAsync("/notificaciones?pagina=2&soloNoLeidas=true");
        Assert.Equal(200,(int)r.StatusCode); var html=WebUtility.HtmlDecode(await r.Content.ReadAsStringAsync());
        Assert.Contains("Marcar todas las recibidas hasta ahora",html); Assert.Contains("Incluye otras páginas y filtros; sólo cambia tu lectura",html);
        Assert.Contains("action=\"/notificaciones/leidas\"",html); Assert.Contains($"action=\"/notificaciones/{BlazorFactory.Event}/leida\"",html);
        Assert.Contains("name=\"__RequestVerificationToken\"",html); Assert.Contains("href=\"/facturas-venta/FV%20%26%20%237\"",html);
        Assert.DoesNotContain($"/facturas-venta/{BlazorFactory.Sale}",html); Assert.Contains("data-ax-notificaciones",html);
        Assert.Contains("value=\"2\"",html); Assert.Contains("name=\"soloNoLeidas\" value=\"true\"",html);
    }
    [Theory][InlineData(401)][InlineData(403)][InlineData(503)]
    public async Task PageErrorsWithdrawProtectedData(int status)
    {
        using var f=new BlazorFactory{UpstreamStatus=status}; using var c=await f.Signed(); using var r=await c.GetAsync("/notificaciones");
        Assert.Equal(200,(int)r.StatusCode);
        var html=WebUtility.HtmlDecode(await r.Content.ReadAsStringAsync());
        Assert.Contains("data-ax-notificaciones-state=\""+(status==401?"sesion_no_valida":status==403?"acceso_denegado":"servicio_no_disponible")+"\"",html);
        Assert.DoesNotContain("FV & #7",html); Assert.DoesNotContain("action=\"/notificaciones/leidas\"",html);
        Assert.DoesNotContain("data-ax-notificaciones-count>7",html);
        Assert.Contains(status==403?"No tiene acceso":status==401?"sesión":"disponible",html,StringComparison.OrdinalIgnoreCase);
    }
}
