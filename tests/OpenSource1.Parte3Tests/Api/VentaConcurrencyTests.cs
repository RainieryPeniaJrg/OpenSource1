/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Dapper;
using Npgsql;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Api;

[Collection(Parte3Collection.Name)]
public sealed class VentaConcurrencyTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task MismaClaveConcurrente_UnaVentaYUnEvento_YActorDistintoNoRecibeReplayAjeno()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        var both = await Task.WhenAll(Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale()), Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale()));
        Assert.All(both, r => Assert.Equal(HttpStatusCode.Created, r.StatusCode));
        var original = await both[0].Content.ReadAsStringAsync();
        Assert.Equal(original, await both[1].Content.ReadAsStringAsync());
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        using var other = await factory.Authenticated("vendedor");
        var sale = await Parte3ApiFactory.PostSale(other, Parte3ApiFactory.Sale());
        Assert.Equal(HttpStatusCode.Created, sale.StatusCode);
        Assert.NotEqual(original, await sale.Content.ReadAsStringAsync());
        Assert.Equal(2, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
        Assert.Equal(96m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
    }

    [Fact]
    public async Task UltimoStockDosClavesConcurrentes_SoloUnaVenta_YRollbackDelSegundoBorrador()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        var both = await Task.WhenAll(Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale(100), "first"),
            Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale(100), "second"));
        Assert.Equal(new[] { 201, 400 }, both.Select(r => (int)r.StatusCode).Order());
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVentaBorrador\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
        Assert.Equal(0m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
    }
}
