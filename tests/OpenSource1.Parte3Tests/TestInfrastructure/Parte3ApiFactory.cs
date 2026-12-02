/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace OpenSource1.Parte3Tests.TestInfrastructure;

/// <summary>Real JWT/Identity and PostgreSQL, in-memory HTTP transport. This does not prove TLS.</summary>
public sealed class Parte3ApiFactory(Parte3Database lab, bool docs = false) : WebApplicationFactory<global::Program>
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Production");
        builder.ConfigureAppConfiguration((_, config) => config.AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = lab.AppConnection,
            ["ConnectionStrings:IdentityConnection"] = lab.IdentityConnection,
            ["Database:ApplyMigrationsOnStartup"] = "false", ["UserSeed:Enabled"] = "false",
            ["Jwt:Issuer"] = "AxionERP.OwnedTests", ["Jwt:Audience"] = "AxionERP.OwnedTests",
            ["Jwt:SigningKey"] = "SyntheticApiFixture_NoProductionKey_2026",
            ["Cors:AllowedOrigins:0"] = "https://web.owned.invalid", ["AllowedHosts"] = "localhost",
            ["OpenApi:Enabled"] = docs.ToString()
        }));
        builder.ConfigureServices(s => s.AddDataProtection().UseEphemeralDataProtectionProvider());
    }

    public HttpClient Anonymous(params DelegatingHandler[] handlers) => CreateDefaultClient(new Uri("https://localhost"), handlers);

    public async Task<HttpClient> Authenticated(string user = "admin", params DelegatingHandler[] handlers)
    {
        var client = Anonymous(handlers);
        var response = await client.PostAsJsonAsync("/api/auth/login", new { userNameOrEmail = user, password = "SyntheticSeedOnly_2026Z" });
        Assert.True(response.IsSuccessStatusCode, $"Owned JWT login failed: {response.StatusCode}");
        using var body = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", body.RootElement.GetProperty("accessToken").GetString());
        return client;
    }

    public static object Sale(decimal quantity = 2, Guid? payer = null) => new
    {
        clienteId = OpenSource1.Infrastructure.Bootstrap.SeedManifest.Client, clienteFacturarAId = payer,
        lineas = new[] { new { productoId = OpenSource1.Infrastructure.Bootstrap.SeedManifest.Product, cantidad = quantity } }
    };

    public static async Task<HttpResponseMessage> PostSale(HttpClient client, object body, string? key = "owned-sale")
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/ventas") { Content = JsonContent.Create(body) };
        if (key is not null) request.Headers.TryAddWithoutValidation("Idempotency-Key", key);
        return await client.SendAsync(request);
    }
}
