/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using Dapper;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Messaging;

[Collection(Parte3Collection.Name)]
public sealed class OutboxRelayTests(Parte3Fixture fixture)
{
    internal sealed class Clock : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = DateTimeOffset.UtcNow;
        public override DateTimeOffset GetUtcNow() => Now;
    }

    internal static Dictionary<string, string?> Settings(RabbitLab broker) => new()
    {
        ["RabbitMq:Host"] = "127.0.0.1", ["RabbitMq:Port"] = broker.Port.ToString(),
        ["RabbitMq:Username"] = "axionlab", ["RabbitMq:Password"] = broker.Password, ["RabbitMq:VirtualHost"] = "axion"
    };

    private static async Task<int> Dispatch(Parte3Database lab)
    {
        await using var scope = lab.Services.CreateAsyncScope();
        var relay = scope.ServiceProvider.GetService<IOutboxRelay>();
        Assert.NotNull(relay);
        return await relay.DispatchOnceAsync(CancellationToken.None);
    }

    [Fact]
    public async Task VentaConBrokerCaido_PermaneceConfirmada_YOutboxSeEntregaAlRecuperar()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqPublisherTests.DeclareQueue(broker);
        var clock = new Clock();
        await using var lab = new Parte3Database(fixture, s => s.AddSingleton<TimeProvider>(clock), Settings(broker));
        await lab.MigrateAsync(); await lab.SeedAsync();
        await broker.StopAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        Assert.Equal(HttpStatusCode.Created, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale())).StatusCode);
        clock.Now = DateTimeOffset.UtcNow.AddSeconds(1);
        Assert.Equal(0, await Dispatch(lab));
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        Assert.Equal(98m, await read.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\" WHERE \"PublishedAtUtc\" IS NULL AND \"Attempts\"=1 AND \"LastError\"='messaging_publish_unavailable'"));
        await broker.RestartAsync(); clock.Now = clock.Now.AddMinutes(3);
        Assert.Equal(1, await Dispatch(lab));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\" WHERE \"PublishedAtUtc\" IS NOT NULL AND \"Attempts\"=2"));
        var queued = Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
        var eventId = await read.ExecuteScalarAsync<Guid>("SELECT \"Id\" FROM \"IntegrationOutbox\"");
        Assert.Equal(eventId.ToString(), queued.GetProperty("properties").GetProperty("message_id").GetString());
        Assert.Equal(0, await Dispatch(lab));
    }

    [Fact]
    public async Task ConfirmSinMarcarPublicado_LeaseExpiraYRepublicaMismoEventoSinOtraVenta()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqPublisherTests.DeclareQueue(broker);
        var clock = new Clock();
        await using var lab = new Parte3Database(fixture, s => s.AddSingleton<TimeProvider>(clock), Settings(broker));
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        Assert.Equal(HttpStatusCode.Created, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale())).StatusCode);
        clock.Now = DateTimeOffset.UtcNow.AddSeconds(1);
        Guid eventId;
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var store = scope.ServiceProvider.GetRequiredService<IOutboxStore>();
            var item = Assert.Single(await store.ClaimAsync(1, "dead-owner", TimeSpan.FromSeconds(30), CancellationToken.None));
            eventId = item.Id;
            await scope.ServiceProvider.GetRequiredService<IVentaEventPublisher>().PublishConfirmedAsync(item.Message, CancellationToken.None);
            // Deliberately leave a real persisted lease after confirmed publication, without marking.
        }
        clock.Now = clock.Now.AddSeconds(31);
        Assert.Equal(1, await Dispatch(lab));
        var first = Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
        var second = Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
        Assert.Equal(eventId.ToString(), first.GetProperty("properties").GetProperty("message_id").GetString());
        Assert.Equal(first.GetProperty("payload").GetString(), second.GetProperty("payload").GetString());
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\" WHERE \"PublishedAtUtc\" IS NOT NULL"));
    }
}
