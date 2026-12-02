/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text.Json;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Api;

[Collection(Parte3Collection.Name)]
public sealed class Parte3OpenApiTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task OpenApi_PublicaCincoRutasConBearerSchemaRequestResponseYEstados_EnProduccionPrivada()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab, docs: true);
        using var client = factory.Anonymous();
        var response = await client.GetAsync("/openapi/v1.json");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        var root = document.RootElement;
        var paths = root.GetProperty("paths");
        foreach (var path in new[] { "/api/productos", "/api/productos/{id}", "/api/clientes/{id}", "/api/ventas", "/api/facturas/{id}" })
        {
            var operation = paths.GetProperty(path).GetProperty(path == "/api/ventas" ? "post" : "get");
            Assert.True(operation.GetProperty("security")[0].TryGetProperty("Bearer", out _));
            Assert.True(operation.GetProperty("responses").TryGetProperty("401", out _));
        }
        var scheme = root.GetProperty("components").GetProperty("securitySchemes").GetProperty("Bearer");
        Assert.Equal("http", scheme.GetProperty("type").GetString());
        Assert.Equal("bearer", scheme.GetProperty("scheme").GetString());
        var sale = paths.GetProperty("/api/ventas").GetProperty("post");
        Assert.Contains(sale.GetProperty("parameters").EnumerateArray(), p => p.GetProperty("name").GetString() == "Idempotency-Key" && p.GetProperty("required").GetBoolean());
        foreach (var code in new[] { "201", "400", "401", "403", "404", "409" }) Assert.True(sale.GetProperty("responses").TryGetProperty(code, out _));
        Assert.True(sale.TryGetProperty("requestBody", out _));
        var ui = await client.GetAsync("/scalar/v1");
        Assert.Equal(HttpStatusCode.OK, ui.StatusCode);
        Assert.DoesNotContain("SyntheticSeed", await ui.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task ProduccionGenerica_NoPublicaDocsSinOptInExplicito()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = factory.Anonymous();
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/openapi/v1.json")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/scalar/v1")).StatusCode);
    }
}
