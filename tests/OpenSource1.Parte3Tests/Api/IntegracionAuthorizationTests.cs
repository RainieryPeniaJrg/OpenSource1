/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Dapper;
using Npgsql;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Operations;

[Collection(Parte3Collection.Name)]
public sealed class IntegracionAuthorizationTests(Parte3Fixture fixture)
{
    [Theory]
    [InlineData("admin", HttpStatusCode.OK)]
    [InlineData("supervisor", HttpStatusCode.OK)]
    [InlineData("vendedor", HttpStatusCode.Forbidden)]
    [InlineData("ejecutor", HttpStatusCode.Forbidden)]
    public async Task Consulta_RespetaRoles_SinAmpliarPermisosGlobales(string user, HttpStatusCode status)
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab); using var client = await factory.Authenticated(user);
        Assert.Equal(status, (await client.GetAsync("/api/integracion/eventos")).StatusCode);
        using var anonymous = factory.Anonymous();
        Assert.Equal(HttpStatusCode.Unauthorized, (await anonymous.GetAsync("/api/integracion/eventos")).StatusCode);
    }

    [Fact]
    public async Task Consulta_FiltrosPaginacionYEstadoReal_NoExponePayloadNiErrorCrudo()
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab); using var client = await factory.Authenticated();
        var sale = await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale());
        Assert.Equal(HttpStatusCode.Created, sale.StatusCode);
        var created = JsonDocument.Parse(await sale.Content.ReadAsStringAsync()).RootElement;
        var id = created.GetProperty("eventoId").GetGuid();
        await using var db = new NpgsqlConnection(lab.AppConnection);
        await db.ExecuteAsync("UPDATE \"IntegrationOutbox\" SET \"LastError\"='synthetic_password_do_not_expose'");
        var response = await client.GetAsync($"/api/integracion/eventos?eventId={id}&estado=pending&page=1&pageSize=1");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var text = await response.Content.ReadAsStringAsync();
        Assert.DoesNotContain("synthetic_password_do_not_expose", text);
        Assert.DoesNotContain("payload", text, StringComparison.OrdinalIgnoreCase);
        var json = JsonDocument.Parse(text).RootElement;
        Assert.Equal(1, json.GetProperty("total").GetInt32());
        var item = Assert.Single(json.GetProperty("items").EnumerateArray());
        Assert.Equal(id, item.GetProperty("eventId").GetGuid());
        Assert.Equal("pending", item.GetProperty("estado").GetString());
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync("/api/integracion/eventos?page=0")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync("/api/integracion/eventos?pageSize=101")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync("/api/integracion/eventos?estado=unknown")).StatusCode);
        var empty = await client.GetFromJsonAsync<JsonElement>($"/api/integracion/eventos?eventId={Guid.NewGuid()}");
        Assert.Equal(0, empty.GetProperty("total").GetInt32());
    }

    [Fact]
    public async Task Replay_SoloAdminConfirmado_MismoEventId_AuditoriaYLibrosInmutables()
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab); using var admin = await factory.Authenticated();
        var sale = await Parte3ApiFactory.PostSale(admin, Parte3ApiFactory.Sale());
        Assert.Equal(HttpStatusCode.Created, sale.StatusCode);
        var created = JsonDocument.Parse(await sale.Content.ReadAsStringAsync()).RootElement;
        var id = created.GetProperty("eventoId").GetGuid();
        var url = $"/api/integracion/eventos/{id}/reintentar";
        foreach (var role in new[] { "supervisor", "vendedor", "ejecutor" })
        {
            using var other = await factory.Authenticated(role);
            Assert.Equal(HttpStatusCode.Forbidden, (await other.PostAsJsonAsync(url, new { confirmar = true })).StatusCode);
        }
        using var anonymous = factory.Anonymous();
        Assert.Equal(HttpStatusCode.Unauthorized, (await anonymous.PostAsJsonAsync(url, new { confirmar = true })).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await admin.PostAsJsonAsync(url, new { confirmar = false })).StatusCode);
        await using var db = new NpgsqlConnection(lab.AppConnection);
        var invoices = await db.ExecuteScalarAsync<long>("SELECT count(*) FROM \"IntegrationOutbox\"");
        await db.ExecuteAsync("UPDATE \"IntegrationOutbox\" SET \"PublishedAtUtc\"=now() WHERE \"Id\"=@id", new { id });
        Assert.Equal(HttpStatusCode.Accepted, (await admin.PostAsJsonAsync(url, new { confirmar = true })).StatusCode);
        Assert.Equal(HttpStatusCode.Accepted, (await admin.PostAsJsonAsync(url, new { confirmar = true })).StatusCode);
        Assert.Equal(invoices, await db.ExecuteScalarAsync<long>("SELECT count(*) FROM \"IntegrationOutbox\""));
        Assert.Equal(1, await db.ExecuteScalarAsync<long>("SELECT count(*) FROM \"IntegrationOutbox\" WHERE \"Id\"=@id AND \"PublishedAtUtc\" IS NULL", new { id }));
        Assert.Equal(2, await db.ExecuteScalarAsync<int>("SELECT \"ReplayCount\" FROM \"IntegrationOperations\" WHERE \"EventId\"=@id", new { id }));
        Assert.False(string.IsNullOrWhiteSpace(await db.ExecuteScalarAsync<string>("SELECT \"LastActor\" FROM \"IntegrationOperations\" WHERE \"EventId\"=@id", new { id })));
        Assert.Equal(HttpStatusCode.NotFound, (await admin.PostAsJsonAsync($"/api/integracion/eventos/{Guid.NewGuid()}/reintentar", new { confirmar = true })).StatusCode);
    }
}
