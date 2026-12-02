/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text.Json;
using Dapper;
using Npgsql;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Api;

[Collection(Parte3Collection.Name)]
public sealed class VentaApiTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task VentaCompleta_201LocationPrecioServidor_YReplayExacto()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        var response = await Parte3ApiFactory.PostSale(client, new
        {
            clienteId = SeedManifest.Client, total = 1, stock = 9999,
            lineas = new[] { new { productoId = SeedManifest.Product, cantidad = 2, precio = 0 } }
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        var original = await response.Content.ReadAsStringAsync();
        using var json = JsonDocument.Parse(original);
        var body = json.RootElement;
        Assert.Equal(236m, body.GetProperty("total").GetDecimal());
        Assert.Equal("DOP", body.GetProperty("moneda").GetString());
        var invoice = body.GetProperty("facturaId").GetString()!;
        Assert.Equal("/api/facturas/" + Uri.EscapeDataString(invoice), response.Headers.Location?.OriginalString);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync(response.Headers.Location)).StatusCode);
        var repeated = await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale());
        Assert.Equal(HttpStatusCode.Created, repeated.StatusCode);
        Assert.Equal(original, await repeated.Content.ReadAsStringAsync());
        Assert.Equal(response.Headers.Location, repeated.Headers.Location);
        Assert.Equal(HttpStatusCode.Conflict, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale(3))).StatusCode);
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(98m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
        Assert.Equal(236m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"ImporteOriginal\") FROM \"MovimientosCliente\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("contains spaces")]
    [InlineData("not/ascii/safe")]
    public async Task ClaveAusenteOInvalida_400SinBorradorParcial(string? key)
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        Assert.Equal(HttpStatusCode.BadRequest, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale(), key)).StatusCode);
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVentaBorrador\""));
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    [InlineData(101)]
    public async Task CantidadInvalidaOStockInsuficiente_400SinLibrosNiNumeroConsumido(int quantity)
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var read = new NpgsqlConnection(lab.AppConnection);
        var numbers = await read.ExecuteScalarAsync<string>("SELECT string_agg(\"UltimoNumeroUsado\",',' ORDER BY \"Id\") FROM \"LineasSerie\"");
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        Assert.Equal(HttpStatusCode.BadRequest, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale(quantity))).StatusCode);
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVentaBorrador\""));
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
        Assert.Equal(100m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
        Assert.Equal(numbers, await read.ExecuteScalarAsync<string>("SELECT string_agg(\"UltimoNumeroUsado\",',' ORDER BY \"Id\") FROM \"LineasSerie\""));
    }

    [Fact]
    public async Task RespuestaPerdidaTrasCommit_ReintentaMismoStatusCuerpoYLocationSinOtraVenta()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        var transport = new DropCommittedResponse();
        using var client = await factory.Authenticated("admin", transport);
        await Assert.ThrowsAsync<HttpRequestException>(() => Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale()));
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        var retry = await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale());
        Assert.Equal(HttpStatusCode.Created, retry.StatusCode);
        Assert.Equal(transport.Body, await retry.Content.ReadAsStringAsync());
        Assert.Equal(transport.Location, retry.Headers.Location?.OriginalString);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
        Assert.Equal(98m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
    }

    private sealed class DropCommittedResponse : DelegatingHandler
    {
        public string? Body { get; private set; }
        public string? Location { get; private set; }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            var response = await base.SendAsync(request, ct);
            if (request.RequestUri!.AbsolutePath == "/api/ventas" && response.StatusCode == HttpStatusCode.Created && Body is null)
            {
                Body = await response.Content.ReadAsStringAsync(ct);
                Location = response.Headers.Location?.OriginalString;
                response.Dispose();
                throw new HttpRequestException("Owned lab dropped committed response");
            }
            return response;
        }
    }
}
