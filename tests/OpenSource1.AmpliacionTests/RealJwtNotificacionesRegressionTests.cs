/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.IdentityModel.Tokens.Jwt;
using System.Diagnostics;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;
using OpenSource1.Application.Security;
using OpenSource1.Application.Services.Auth;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Infrastructure.Services.Auth;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class RealJwtNotificacionesRegressionTests(AmpliacionLab lab)
{
    private const string Reader="T6/Exact-Reader";
    private sealed class PrincipalObserver : IClaimsTransformation
    {
        public Task<ClaimsPrincipal> TransformAsync(ClaimsPrincipal p)
        {
            var ids=p.FindAll(ClaimTypes.NameIdentifier).ToArray();
            var record=new { authenticated=p.Identity?.IsAuthenticated==true, identifierCount=ids.Length,
                equivalent=ids.Length>0&&ids.All(c=>string.Equals(c.Value,ids[0].Value,StringComparison.Ordinal)),
                types=ids.Select(c=>new { type=c.Type,propertyKeys=c.Properties.Keys.ToArray(),originalSubKeys=c.Properties.Where(x=>x.Value=="sub").Select(x=>x.Key).ToArray() }).ToArray() };
            var directory=Environment.GetEnvironmentVariable("AXION_SCRATCH")??throw new InvalidOperationException("Private scratch required");
            var file=Path.Combine(directory,"mapped-principal-"+Guid.NewGuid().ToString("N")+".json");
            File.WriteAllText(file,JsonSerializer.Serialize(record));File.SetUnixFileMode(file,UnixFileMode.UserRead|UnixFileMode.UserWrite);
            return Task.FromResult(p); // observe only, never alter the authenticated production principal
        }
    }
    private async Task<(ApiFactory Factory,string Password)> Fresh()
    {
        var db=await lab.NewDatabase();await using(var schema=AmpliacionLab.Identity(db))await schema.Database.MigrateAsync();
        var f=new ApiFactory { IdentityConnection=db,Configure=s=>{s.RemoveAll<IAuthService>();s.AddScoped<IAuthService,AuthService>();s.AddSingleton<IClaimsTransformation,PrincipalObserver>();} };
        var password="Aa9!"+Guid.NewGuid().ToString("N");
        await using(var scope=f.Services.CreateAsyncScope())
        {
            var users=scope.ServiceProvider.GetRequiredService<UserManager<Usuario>>();var roles=scope.ServiceProvider.GetRequiredService<RoleManager<IdentityRole>>();
            Assert.True((await roles.CreateAsync(new("Administrador"))).Succeeded);
            Assert.True((await users.CreateAsync(new Usuario{Id=Reader,UserName="t6.own",Email="t6@owned.invalid",IsActive=true},password)).Succeeded);
            Assert.True((await users.AddToRoleAsync((await users.FindByIdAsync(Reader))!,"Administrador")).Succeeded);
        }
        return(f,password);
    }
    [Fact]
    public async Task ProductionIssuerMappedEquivalentIdentityAuthorizesAllFourOperations()
    {
        var (f,password)=await Fresh();await using var lifetime=f;using var http=f.Client(bearer:false);
        using var login=await http.PostAsJsonAsync("/api/auth/login",new{userNameOrEmail="t6.own",password});Assert.Equal(HttpStatusCode.OK,login.StatusCode);
        using var doc=JsonDocument.Parse(await login.Content.ReadAsStringAsync());http.DefaultRequestHeaders.Authorization=new AuthenticationHeaderValue("Bearer",doc.RootElement.GetProperty("accessToken").GetString());
        using var me=await http.GetAsync("/api/auth/me");Assert.Equal(HttpStatusCode.OK,me.StatusCode);
        foreach(var (method,path) in new[]{("GET","/api/notificaciones"),("GET","/api/notificaciones/resumen"),("POST","/api/notificaciones/11111111-1111-1111-1111-111111111111/leida"),("POST","/api/notificaciones/leidas")})
        {
            using var response=await http.SendAsync(new(new HttpMethod(method),path));Assert.Equal(method=="GET"?HttpStatusCode.OK:HttpStatusCode.NoContent,response.StatusCode);
        }
        Assert.Equal(4,f.StoreCalls);Assert.All(f.Readers,id=>Assert.Equal(Reader,id));
    }
    [Theory]
    [InlineData("absent",401)][InlineData("blank",401)][InlineData("space",401)][InlineData("conflict",401)][InlineData("case-conflict",401)][InlineData("duplicate-explicit",401)]
    [InlineData("signed-role-missing",403)]
    public async Task ValidatedSignedNegativeIdentitiesNeverReachStore(string scenario,int expected)
    {
        var(f,_)=await Fresh();await using var lifetime=f;using var http=f.Client(bearer:false);
        var claims=new List<Claim>();
        if(scenario!="absent")
        {
            var id=scenario=="blank"?"":scenario=="space"?" ":Reader;
            if(scenario!="duplicate-explicit")claims.Add(new("sub",id));
            if(scenario is "conflict" or "case-conflict" or "duplicate-explicit")claims.Add(new(ClaimTypes.NameIdentifier,scenario=="conflict"?"other":scenario=="case-conflict"?Reader.ToUpperInvariant():Reader));
            if(scenario=="duplicate-explicit")claims.Add(new(ClaimTypes.NameIdentifier,Reader));
        }
        if(scenario!="signed-role-missing")claims.Add(new(ClaimTypes.Role,"Administrador"));
        var options=f.Services.GetRequiredService<IOptions<JwtOptions>>().Value;
        var jwt=new JwtSecurityToken(options.Issuer,options.Audience,claims,DateTime.UtcNow.AddMinutes(-1),DateTime.UtcNow.AddMinutes(5),new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(options.SigningKey)),SecurityAlgorithms.HmacSha256));
        http.DefaultRequestHeaders.Authorization=new("Bearer",new JwtSecurityTokenHandler().WriteToken(jwt));
        using var response=await http.GetAsync("/api/notificaciones?pagina=invalid");Assert.Equal(expected,(int)response.StatusCode);Assert.Equal(0,f.StoreCalls);
    }
    [Fact]
    public async Task ProductionJwtRealIdentitySocketOutageIs503NotAnonymous401()
    {
        var(f,password)=await Fresh();await using var lifetime=f;using var http=f.Client(bearer:false);
        using var login=await http.PostAsJsonAsync("/api/auth/login",new{userNameOrEmail="t6.own",password});Assert.Equal(HttpStatusCode.OK,login.StatusCode);
        using var document=JsonDocument.Parse(await login.Content.ReadAsStringAsync());http.DefaultRequestHeaders.Authorization=new("Bearer",document.RootElement.GetProperty("accessToken").GetString());
        var resource=Assert.Single(Directory.GetFiles(lab.Scratch,"axion-ampliacion-t1-*.json").Where(p=>!p.EndsWith(".exit.json",StringComparison.Ordinal)));
        using var metadata=JsonDocument.Parse(await File.ReadAllTextAsync(resource));var id=metadata.RootElement.GetProperty("container").GetString()!;
        Assert.Equal("t_9dc00486",(await Docker("inspect","--format","{{index .Config.Labels \"axion.ampliacion.owner\"}}",id)).Trim());
        Assert.Equal(Environment.GetEnvironmentVariable("AXION_RUN_ID"),(await Docker("inspect","--format","{{index .Config.Labels \"axion.ampliacion.run\"}}",id)).Trim());
        await Docker("pause",id);
        try
        {
            using var response=await http.GetAsync("/api/notificaciones?pagina=invalid");Assert.Equal(HttpStatusCode.ServiceUnavailable,response.StatusCode);Assert.Equal(0,f.StoreCalls);
        }
        finally{await Docker("unpause",id);}
        using var recovered=await http.GetAsync("/api/notificaciones");Assert.Equal(HttpStatusCode.OK,recovered.StatusCode);
    }
    private static async Task<string> Docker(params string[] args)
    {
        var start=new ProcessStartInfo("docker"){RedirectStandardOutput=true,RedirectStandardError=true};foreach(var arg in args)start.ArgumentList.Add(arg);
        using var process=Process.Start(start)??throw new InvalidOperationException("Own PostgreSQL control unavailable");
        var output=process.StandardOutput.ReadToEndAsync();var errors=process.StandardError.ReadToEndAsync();await process.WaitForExitAsync();await errors;
        if(process.ExitCode!=0)throw new InvalidOperationException("Own PostgreSQL control failed");return await output;
    }
}
