/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Net.Http.Json;
using System.Security.Claims;
using System.Security.Cryptography;
using Dapper;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using OpenSource1.Application.Services.Auth;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Infrastructure.Services.Auth;
using Npgsql;
using OpenSource1.Api.Security;
using Moq;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class NotificacionesApiTests(AmpliacionLab lab)
{
    public static TheoryData<string,string> Operations => new()
    {
        { "GET", "/api/notificaciones" }, { "GET", "/api/notificaciones/resumen" },
        { "POST", "/api/notificaciones/11111111-1111-1111-1111-111111111111/leida" }, { "POST", "/api/notificaciones/leidas" }
    };
    [Theory, MemberData(nameof(Operations))]
    public async Task CurrentAuthorityForEveryOperation(string method, string url)
    {
        await using var f = new ApiFactory(); using var c = f.Client();
        f.Current = f.Current! with { Roles = [] };
        using var denied = await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.Forbidden, denied.StatusCode);
        Assert.True(denied.Headers.CacheControl?.NoStore);
        f.Current = null;
        using var inactive = await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.Unauthorized, inactive.StatusCode);
        Assert.Equal(2, f.IdentityCalls);
        Assert.Equal(0,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task IdentityFailureIs503NotMissingOrZero(string method, string url)
    {
        await using var f = new ApiFactory { Failure = new TimeoutException("Private dependency detail") }; using var c = f.Client();
        using var r = await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.ServiceUnavailable, r.StatusCode);
        Assert.DoesNotContain("Private dependency detail",await r.Content.ReadAsStringAsync());
        Assert.Equal(0,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task InvalidJwtAndCookieNeverAuthorize(string method, string url)
    {
        await using var f = new ApiFactory(); using var c = f.Client(bearer:false);
        c.DefaultRequestHeaders.Add("Cookie","AxionERP.Auth=untrusted");
        using var anonymous = await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.Unauthorized,anonymous.StatusCode);
        c.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer","invalid");
        using var invalid = await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.Unauthorized,invalid.StatusCode);
        Assert.Equal(0,f.IdentityCalls); Assert.Equal(0,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task RetainedRoleWorksButPromotionRequiresSignedRole(string method,string url)
    {
        await using var f = new ApiFactory(); using var c = f.Client();
        f.Current = f.Current! with { Roles = ["Supervisor"] };
        using var allowed = await c.SendAsync(new(new(method),url));
        Assert.Equal(method=="GET" ? HttpStatusCode.OK : HttpStatusCode.NoContent,allowed.StatusCode);
        Assert.Equal(["reader/string-A"],f.Readers);
        foreach(var signedRoles in new string[][] { [], ["Vendedor"] })
        {
            using var old = f.Client(roles:signedRoles);
            using var promoted = await old.SendAsync(new(new(method),url));
            Assert.Equal(HttpStatusCode.Forbidden,promoted.StatusCode);
            var saved=f.Current; f.Current=null;
            using var inactiveWithoutRole = await old.SendAsync(new(new(method),url));
            Assert.Equal(HttpStatusCode.Unauthorized,inactiveWithoutRole.StatusCode);
            f.Current=saved;
        }
        Assert.Equal(1,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task AmbiguousMissingBlankAndDiscrepantIdentityAre401(string method,string url)
    {
        await using var f = new ApiFactory();
        foreach (var ids in new string[][] { [], [""], [" "], ["reader/string-A","reader/string-B"], ["reader/string-A","reader/string-A"] })
        {
            using var c=f.Client(ids:ids); using var r=await c.SendAsync(new(new(method),url));
            Assert.Equal(HttpStatusCode.Unauthorized,r.StatusCode);
        }
        using var valid=f.Client(); f.Current=f.Current! with { UserId="different" };
        using var mismatch=await valid.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.Unauthorized,mismatch.StatusCode); Assert.Equal(0,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task ReaderCannotBeSupplied(string method,string url)
    {
        await using var f=new ApiFactory(); using var c=f.Client();
        foreach (var query in new[] { "?userId=other", "?USERID=other" })
        {
            using var r=await c.SendAsync(new(new(method),url+query)); Assert.Equal(HttpStatusCode.BadRequest,r.StatusCode);
        }
        foreach (var body in new[] { "{\"userId\":\"other\"}","{}","{\"pagina\":2}","[]" })
        {
            using var request=new HttpRequestMessage(new(method),url) { Content=new StringContent(body,Encoding.UTF8,"application/json") };
            using var r=await c.SendAsync(request); Assert.Equal(HttpStatusCode.BadRequest,r.StatusCode);
        }
        Assert.Equal(0,f.StoreCalls); Assert.Empty(f.Readers);
    }
    [Theory]
    [InlineData("?pagina=0")][InlineData("?pagina=notint")][InlineData("?tamanoPagina=0")]
    [InlineData("?tamanoPagina=101")][InlineData("?soloNoLeidas=invalid")]
    public async Task GatePrecedesBusinessValidation(string query)
    {
        await using var f=new ApiFactory(); using var c=f.Client();
        f.Current=null; using var denied=await c.GetAsync("/api/notificaciones"+query);
        Assert.Equal(HttpStatusCode.Unauthorized,denied.StatusCode);
        f.Current=new("reader/string-A","Synthetic","reader@owned.invalid",null,["Administrador"],[]);
        using var invalid=await c.GetAsync("/api/notificaciones"+query);
        Assert.Equal(HttpStatusCode.BadRequest,invalid.StatusCode); Assert.Equal(0,f.StoreCalls);
    }
    [Theory]
    [InlineData("not-guid")][InlineData("00000000-0000-0000-0000-000000000000")]
    public async Task InvalidEventIdIs400AfterGate(string id)
    {
        await using var f=new ApiFactory(); using var c=f.Client();
        using var r=await c.PostAsync($"/api/notificaciones/{id}/leida",null);
        Assert.Equal(HttpStatusCode.BadRequest,r.StatusCode); Assert.Equal(0,f.StoreCalls);
        f.Current=null; using var denied=await c.PostAsync($"/api/notificaciones/{id}/leida",null);
        Assert.Equal(HttpStatusCode.Unauthorized,denied.StatusCode);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task ActiveForeignRoleIs403AndDependencyCancellationIs503(string method,string url)
    {
        await using var f=new ApiFactory(); using var c=f.Client(); f.Current=f.Current! with { Roles=["Vendedor"] };
        using var r=await c.SendAsync(new(new(method),url)); Assert.Equal(HttpStatusCode.Forbidden,r.StatusCode);
        f.Failure=new OperationCanceledException(); using var timeout=await c.SendAsync(new(new(method),url));
        Assert.Equal(HttpStatusCode.ServiceUnavailable,timeout.StatusCode); Assert.Equal(0,f.StoreCalls);
    }
    [Theory, MemberData(nameof(Operations))]
    public async Task PersistedIdentityChangesApplyToSameJwtOnNextRequest(string method,string url)
    {
        var db=await lab.NewDatabase();await using(var schema=AmpliacionLab.Identity(db)) await schema.Database.MigrateAsync();
        await using var f=new ApiFactory { IdentityConnection=db, Configure=s=>
        {
            s.RemoveAll<IAuthService>();s.AddScoped<IAuthService,AuthService>();
        }};
        using var client=f.Client();var password="aA1"+Convert.ToHexString(RandomNumberGenerator.GetBytes(24));
        await using(var scope=f.Services.CreateAsyncScope())
        {
            var users=scope.ServiceProvider.GetRequiredService<UserManager<Usuario>>();var roles=scope.ServiceProvider.GetRequiredService<RoleManager<IdentityRole>>();
            foreach(var role in new[]{"Administrador","Supervisor"})Assert.True((await roles.CreateAsync(new(role))).Succeeded);
            var user=new Usuario{Id="reader/string-A",UserName="owned.reader",Email="reader@owned.invalid",IsActive=true};
            Assert.True((await users.CreateAsync(user,password)).Succeeded);
            Assert.True((await users.AddToRolesAsync(user,["Administrador","Supervisor"])).Succeeded);
        }
        async Task Check(HttpStatusCode status)
        {using var r=await client.SendAsync(new(new(method),url));Assert.Equal(status,r.StatusCode);Assert.True(r.Headers.CacheControl?.NoStore);}
        await Check(method=="GET"?HttpStatusCode.OK:HttpStatusCode.NoContent);
        await using var connection=new NpgsqlConnection(db);
        await connection.ExecuteAsync("DELETE FROM \"AspNetUserRoles\" WHERE \"RoleId\"=(SELECT \"Id\" FROM \"AspNetRoles\" WHERE \"Name\"='Administrador')");
        await Check(method=="GET"?HttpStatusCode.OK:HttpStatusCode.NoContent); // retained Supervisor
        f.StoreCalls=0;
        await connection.ExecuteAsync("DELETE FROM \"AspNetUserRoles\" WHERE \"UserId\"='reader/string-A'");
        await Check(HttpStatusCode.Forbidden);Assert.Equal(0,f.StoreCalls);
        await connection.ExecuteAsync("UPDATE \"AspNetUsers\" SET \"IsActive\"=false WHERE \"Id\"='reader/string-A'");
        await Check(HttpStatusCode.Unauthorized);Assert.Equal(0,f.StoreCalls);
        using var login=await client.PostAsJsonAsync("/api/auth/login",new{userNameOrEmail="owned.reader",password});
        Assert.Equal(HttpStatusCode.Unauthorized,login.StatusCode);
        await connection.ExecuteAsync("DELETE FROM \"AspNetUsers\" WHERE \"Id\"='reader/string-A'");
        await Check(HttpStatusCode.Unauthorized);Assert.Equal(0,f.StoreCalls);
    }
    [Fact]
    public async Task ClientCancellationIsNotAccountAbsence()
    {
        var auth=new Moq.Mock<IAuthService>();using var cancel=new CancellationTokenSource();cancel.Cancel();
        auth.Setup(x=>x.GetCurrentUserAsync(Moq.It.IsAny<string>(),Moq.It.IsAny<CancellationToken>())).ThrowsAsync(new OperationCanceledException(cancel.Token));
        var gate=new NotificacionesAccessGate(auth.Object);
        var principal=new ClaimsPrincipal(new ClaimsIdentity([new(ClaimTypes.NameIdentifier,"string/id"),new(ClaimTypes.Role,"Administrador")],"Bearer"));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(()=>gate.CheckAsync(principal,cancel.Token));
    }
    [Fact]
    public async Task OpenApiDescribesFourRoutesAndDependency503()
    {
        await using var f=new ApiFactory(); using var c=f.Client();
        using var r=await c.GetAsync("/openapi/v1.json"); Assert.Equal(HttpStatusCode.OK,r.StatusCode);
        using var json=JsonDocument.Parse(await r.Content.ReadAsStringAsync());
        foreach (var (method,url) in new[] {("get","/api/notificaciones"),("get","/api/notificaciones/resumen"),("post","/api/notificaciones/{eventId}/leida"),("post","/api/notificaciones/leidas")})
        {
            var op=json.RootElement.GetProperty("paths").GetProperty(url).GetProperty(method);
            Assert.True(op.GetProperty("responses").TryGetProperty("503",out _));
            Assert.True(op.TryGetProperty("security",out _));
            if(url=="/api/notificaciones")
            {
                Assert.True(op.TryGetProperty("parameters",out var declared),"Feed query parameters must be described.");
                var parameters=declared.EnumerateArray().ToDictionary(p=>p.GetProperty("name").GetString()!);
                Assert.Equal(3,parameters.Count);
                Assert.Equal(1,parameters["pagina"].GetProperty("schema").GetProperty("minimum").GetInt32());
                Assert.Equal(20,parameters["tamanoPagina"].GetProperty("schema").GetProperty("default").GetInt32());
                Assert.Equal(100,parameters["tamanoPagina"].GetProperty("schema").GetProperty("maximum").GetInt32());
                Assert.False(parameters["soloNoLeidas"].GetProperty("schema").GetProperty("default").GetBoolean());
            }
        }
    }
}