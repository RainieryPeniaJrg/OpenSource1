/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Diagnostics;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Dapper;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Integration;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;
using RabbitMQ.Client;

namespace OpenSource1.Parte3Tests.Consumption;

[Collection(Parte3Collection.Name)]
public sealed class ConsumerTransportTests(Parte3Fixture fixture)
{
    private static IConfiguration Config(RabbitLab broker) => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["RabbitMq:Host"] = "127.0.0.1", ["RabbitMq:Port"] = broker.Port.ToString(),
            ["RabbitMq:Username"] = "axionlab", ["RabbitMq:Password"] = broker.Password,
            ["RabbitMq:VirtualHost"] = "axion"
        }).Build();

    private static Dictionary<string, string?> Settings(RabbitLab broker) => Config(broker).AsEnumerable()
        .ToDictionary(x => x.Key, x => x.Value);

    private static Task Run(Parte3Database lab, CancellationToken ct)
    {
        var consumer = lab.Services.GetService<IVentaEventConsumer>();
        Assert.NotNull(consumer);
        return consumer.RunAsync(ct);
    }

    private static async Task Publish(RabbitLab broker, byte[] body, string? messageId = null)
    {
        await using var connection = await RabbitMqOptions.Read(Config(broker)).Factory().CreateConnectionAsync();
        await using var channel = await connection.CreateChannelAsync(new CreateChannelOptions(true, true));
        await channel.BasicPublishAsync(RabbitMqTopology.Exchange, RabbitMqTopology.RoutingKey, true,
            new BasicProperties { Persistent = true, ContentType = "application/json", MessageId = messageId }, body);
    }

    private static async Task Until(Func<Task<bool>> condition, int seconds = 35)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(seconds));
        while (!await condition()) await Task.Delay(150, deadline.Token);
    }

    private static async Task<int> Count(Parte3Database lab, string table)
    {
        Assert.Contains(table, new[] { "IntegrationInbox", "NotificacionesVenta" });
        await using var db = new NpgsqlConnection(lab.AppConnection);
        return await db.ExecuteScalarAsync<int>($"SELECT count(*) FROM \"{table}\"");
    }

    private static async Task Stop(CancellationTokenSource cancel, Task run)
    {
        cancel.Cancel();
        try { await run.WaitAsync(TimeSpan.FromSeconds(15)); }
        catch (OperationCanceledException) when (cancel.IsCancellationRequested) { }
    }

    [Fact]
    public async Task BrokerReal_DuplicadosYReinicio_ConfirmaInboxYEfectoAntesDeAck()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqTopology.EnsureAsync(Config(broker), CancellationToken.None);
        await using var lab = new Parte3Database(fixture, settings: Settings(broker)); await lab.MigrateAsync();
        using var cancel = new CancellationTokenSource(); var run = Run(lab, cancel.Token);
        try
        {
            var message = OutboxStoreTests.Message();
            var body = JsonSerializer.SerializeToUtf8Bytes(message, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            await Publish(broker, body, message.EventId.ToString());
            await Publish(broker, body, message.EventId.ToString());
            await Until(async () => await Count(lab, "NotificacionesVenta") == 1);
            Assert.Equal(1, await Count(lab, "IntegrationInbox"));
            await Stop(cancel, run);
            // Simulates the commit/ACK ambiguity by delivering the already committed event again.
            using var restart = new CancellationTokenSource(); var rerun = Run(lab, restart.Token);
            try
            {
                await Publish(broker, body, message.EventId.ToString());
                await Until(async () =>
                {
                    var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.Queue);
                    return q.TryGetProperty("messages", out var n) && n.GetInt32() == 0;
                });
                Assert.Equal(1, await Count(lab, "IntegrationInbox"));
                Assert.Equal(1, await Count(lab, "NotificacionesVenta"));
            }
            finally { await Stop(restart, rerun); }
        }
        finally { await Stop(cancel, run); }
    }

    [Fact]
    public async Task MalformedYVersionDesconocida_DlqReal_SinInboxNiEfecto()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqTopology.EnsureAsync(Config(broker), CancellationToken.None);
        await using var lab = new Parte3Database(fixture, settings: Settings(broker)); await lab.MigrateAsync();
        using var cancel = new CancellationTokenSource(); var run = Run(lab, cancel.Token);
        try
        {
            await Publish(broker, Encoding.UTF8.GetBytes("{malformed"));
            var invalid = OutboxStoreTests.Message() with { SchemaVersion = 2 };
            await Publish(broker, JsonSerializer.SerializeToUtf8Bytes(invalid, new JsonSerializerOptions(JsonSerializerDefaults.Web)), invalid.EventId.ToString());
            await Until(async () =>
            {
                var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.DeadQueue);
                return q.TryGetProperty("messages_ready", out var n) && n.GetInt32() == 2;
            });
            Assert.Equal(0, await Count(lab, "IntegrationInbox"));
            Assert.Equal(0, await Count(lab, "NotificacionesVenta"));
            var dead = Assert.Single((await broker.GetMessage(RabbitMqTopology.DeadQueue)).EnumerateArray());
            Assert.Equal(2, dead.GetProperty("properties").GetProperty("delivery_mode").GetInt32());
        }
        finally { await Stop(cancel, run); }
    }

    [Fact]
    public async Task ErrorTransitorio_TresRetryDiferidosRealesYLuegoDlq_SinBucleInmediato()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqTopology.EnsureAsync(Config(broker), CancellationToken.None);
        await using var lab = new Parte3Database(fixture, settings: Settings(broker)); await lab.MigrateAsync();
        await using var db = new NpgsqlConnection(lab.AppConnection);
        await db.ExecuteAsync("""
            CREATE SEQUENCE lab_consumer_attempts;
            CREATE FUNCTION lab_consumer_reject() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN PERFORM nextval('lab_consumer_attempts'); RAISE EXCEPTION 'synthetic_transient'; END $$;
            CREATE TRIGGER lab_consumer_failure BEFORE INSERT ON "NotificacionesVenta"
            FOR EACH ROW EXECUTE FUNCTION lab_consumer_reject();
            """);
        using var cancel = new CancellationTokenSource(); var run = Run(lab, cancel.Token);
        try
        {
            var message = OutboxStoreTests.Message(); var timer = Stopwatch.StartNew();
            await Publish(broker, JsonSerializer.SerializeToUtf8Bytes(message, new JsonSerializerOptions(JsonSerializerDefaults.Web)), message.EventId.ToString());
            await Until(async () =>
            {
                var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.DeadQueue);
                return q.TryGetProperty("messages_ready", out var n) && n.GetInt32() == 1;
            }, 260);
            Assert.True(timer.Elapsed >= TimeSpan.FromSeconds(150), "Retry must respect 5/30/120 second delays.");
            Assert.Equal(4, await db.ExecuteScalarAsync<long>("SELECT last_value FROM lab_consumer_attempts"));
            Assert.Equal(0, await Count(lab, "IntegrationInbox"));
            Assert.Equal(0, await Count(lab, "NotificacionesVenta"));
            var dead = Assert.Single((await broker.GetMessage(RabbitMqTopology.DeadQueue)).EnumerateArray());
            Assert.Equal(3, dead.GetProperty("properties").GetProperty("headers").GetProperty(RetryPolicy.AttemptHeader).GetInt32());
            Assert.Equal(message.EventId.ToString(), dead.GetProperty("properties").GetProperty("message_id").GetString());
        }
        finally { await Stop(cancel, run); }
    }

    [Fact]
    public async Task DlqSinDestino_NoAckOriginal_YRecuperacionNoPierdeMensaje()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await RabbitMqTopology.EnsureAsync(Config(broker), CancellationToken.None);
        await using var lab = new Parte3Database(fixture, settings: Settings(broker)); await lab.MigrateAsync();
        (await broker.Management.DeleteAsync("queues/axion/" + RabbitMqTopology.DeadQueue)).EnsureSuccessStatusCode();
        using var cancel = new CancellationTokenSource(); var run = Run(lab, cancel.Token);
        await Publish(broker, Encoding.UTF8.GetBytes("{malformed"));
        // The contract permits a bounded reconnect/requeue loop; do not require a specific exception.
        // Cancellation closes this subscriber and makes the still-unacknowledged original ready again.
        await Until(async () =>
        {
            var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.Queue);
            return q.TryGetProperty("messages", out var n) && n.GetInt32() == 1;
        });
        await Stop(cancel, run);
        await Until(async () =>
        {
            var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.Queue);
            return q.TryGetProperty("messages_ready", out var n) && n.GetInt32() == 1;
        });
        Assert.Equal(0, await Count(lab, "IntegrationInbox"));
        await RabbitMqTopology.EnsureAsync(Config(broker), CancellationToken.None);
        using var recovered = new CancellationTokenSource(); var rerun = Run(lab, recovered.Token);
        try
        {
            await Until(async () =>
            {
                var q = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + RabbitMqTopology.DeadQueue);
                return q.TryGetProperty("messages_ready", out var n) && n.GetInt32() == 1;
            });
        }
        finally { await Stop(recovered, rerun); }
    }
}
