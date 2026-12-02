/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Dapper;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Queries;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;
using RabbitMQ.Client;
namespace OpenSource1.Parte3Tests.Operations;

[Collection(Parte3Collection.Name)]
public sealed class IntegrationConsumerStateTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task ErrorRealDelConsumidor_EstadoRetryVisible_SinRepetirVenta()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        var settings = new Dictionary<string,string?>
        {
            ["RabbitMq:Host"]="127.0.0.1", ["RabbitMq:Port"]=broker.Port.ToString(),
            ["RabbitMq:VirtualHost"]="axion", ["RabbitMq:Username"]="axionlab", ["RabbitMq:Password"]=broker.Password
        };
        var config = new ConfigurationBuilder().AddInMemoryCollection(settings).Build();
        await RabbitMqTopology.EnsureAsync(config, CancellationToken.None);
        await using var lab = new Parte3Database(fixture, settings:settings); await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab); using var client = await factory.Authenticated();
        Assert.Equal(System.Net.HttpStatusCode.Created, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale())).StatusCode);
        await using var db = new NpgsqlConnection(lab.AppConnection);
        var id = await db.ExecuteScalarAsync<Guid>("SELECT \"Id\" FROM \"IntegrationOutbox\"");
        var payload = await db.ExecuteScalarAsync<string>("SELECT \"Payload\"::text FROM \"IntegrationOutbox\"");
        Assert.NotNull(payload);
        var body = Encoding.UTF8.GetBytes(payload);
        await db.ExecuteAsync("""
            CREATE FUNCTION lab_ops_reject() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'synthetic_failure'; END $$;
            CREATE TRIGGER lab_ops_reject BEFORE INSERT ON "NotificacionesVenta"
            FOR EACH ROW EXECUTE FUNCTION lab_ops_reject();
            """);
        using var cancel = new CancellationTokenSource();
        var running = lab.Services.GetRequiredService<IVentaEventConsumer>().RunAsync(cancel.Token);
        try
        {
            await using var connection = await RabbitMqOptions.Read(config).Factory().CreateConnectionAsync();
            await using var channel = await connection.CreateChannelAsync(new CreateChannelOptions(true,true));
            await channel.BasicPublishAsync(RabbitMqTopology.Exchange, RabbitMqTopology.RoutingKey, true,
                new BasicProperties { Persistent=true, ContentType="application/json", MessageId=id.ToString() }, body);
            string? state = null;
            var timer = System.Diagnostics.Stopwatch.StartNew();
            while (timer.Elapsed < TimeSpan.FromSeconds(10))
            {
                var page = await client.GetFromJsonAsync<IntegracionPagina>($"/api/integracion/eventos?eventId={id}");
                state = Assert.Single(page!.Items).Estado;
                if (state == "retry") break;
                await Task.Delay(100);
            }
            Assert.Equal("retry", state);
            Assert.Equal(1, await db.ExecuteScalarAsync<long>("SELECT count(*) FROM \"IntegrationOutbox\""));
            Assert.Equal(0, await db.ExecuteScalarAsync<long>("SELECT count(*) FROM \"IntegrationInbox\""));
        }
        finally
        {
            cancel.Cancel();
            try { await running.WaitAsync(TimeSpan.FromSeconds(15)); }
            catch (OperationCanceledException) when (cancel.IsCancellationRequested) { }
        }
    }
}
