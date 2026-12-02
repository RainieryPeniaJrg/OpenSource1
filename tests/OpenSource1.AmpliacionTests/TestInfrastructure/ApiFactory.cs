/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Security.Cryptography;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.IdentityModel.Tokens;
using Moq;
using OpenSource1.Application.Services.Auth;
using OpenSource1.Application.Services.Auth.Dtos;
using OpenSource1.Application.Features.Notificaciones;

namespace OpenSource1.AmpliacionTests.TestInfrastructure;

public sealed class ApiFactory : WebApplicationFactory<global::Program>
{
    private readonly byte[] key = RandomNumberGenerator.GetBytes(48);
    public Mock<IAuthService> Auth { get; } = new();
    public int IdentityCalls;
    public CurrentUserResponse? Current = new("reader/string-A", "Synthetic", "reader@owned.invalid", null, ["Administrador"], []);
    public Exception? Failure;
    public Action<IServiceCollection>? Configure;
    public string EnvironmentName { get; init; } = Environments.Production;
    public string? IdentityConnection;
    public int StoreCalls;
    public List<string> Readers { get; } = [];
    public ApiFactory()
    {
        Auth.Setup(x => x.GetCurrentUserAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns((string id, CancellationToken ct) => { IdentityCalls++; return Failure is null ? Task.FromResult<CurrentUserResponse?>(Current) : Task.FromException<CurrentUserResponse?>(Failure); });
    }
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment(EnvironmentName);
        builder.ConfigureAppConfiguration((_, c) => c.AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Jwt:SigningKey"] = Convert.ToBase64String(key), ["Jwt:Issuer"] = "T1.owned", ["Jwt:Audience"] = "T1.owned",
            ["Cors:AllowedOrigins:0"] = "https://owned.invalid", ["UserSeed:Enabled"] = "false", ["Database:ApplyMigrationsOnStartup"] = "false",
            ["AllowedHosts"] = "localhost", ["OpenApi:Enabled"] = "true"
            , ["ConnectionStrings:IdentityConnection"] = IdentityConnection
        }));
        builder.ConfigureServices(s =>
        {
            s.RemoveAll<IHostedService>(); s.RemoveAll<IAuthService>(); s.AddSingleton(Auth.Object);
            s.RemoveAll<INotificacionesLecturas>(); s.AddSingleton<INotificacionesLecturas>(new SpyStore(this));
            s.AddDataProtection().UseEphemeralDataProtectionProvider(); Configure?.Invoke(s);
        });
    }
    public HttpClient Client(string[]? roles = null, string[]? ids = null, bool bearer = true)
    {
        var client = CreateDefaultClient(new Uri("https://localhost"));
        if (bearer)
        {
            var claims = (ids ?? ["reader/string-A"]).Select(id => new Claim(ClaimTypes.NameIdentifier, id))
                .Concat((roles ?? ["Administrador"]).Select(r => new Claim(ClaimTypes.Role, r)));
            var token = new JwtSecurityToken("T1.owned", "T1.owned", claims, DateTime.UtcNow.AddMinutes(-1), DateTime.UtcNow.AddMinutes(5),
                new SigningCredentials(new SymmetricSecurityKey(System.Text.Encoding.UTF8.GetBytes(Convert.ToBase64String(key))), SecurityAlgorithms.HmacSha256));
            client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", new JwtSecurityTokenHandler().WriteToken(token));
        }
        return client;
    }
    private sealed class SpyStore(ApiFactory f) : INotificacionesLecturas
    {
        private void Called(string id) { f.StoreCalls++; f.Readers.Add(id); }
        public Task<NotificacionesPagina> ConsultarAsync(string id, NotificacionesFiltro filter, CancellationToken ct)
        { Called(id); return Task.FromResult(new NotificacionesPagina([],filter.Pagina,filter.TamanoPagina,0,0)); }
        public Task<NotificacionesResumen> ResumenAsync(string id,CancellationToken ct)
        { Called(id); return Task.FromResult(new NotificacionesResumen(0)); }
        public Task<LecturaResultado> MarcarAsync(string id,Guid eventId,CancellationToken ct)
        { Called(id); return Task.FromResult(LecturaResultado.Registrada); }
        public Task MarcarTodasAsync(string id,CancellationToken ct) { Called(id); return Task.CompletedTask; }
    }
}