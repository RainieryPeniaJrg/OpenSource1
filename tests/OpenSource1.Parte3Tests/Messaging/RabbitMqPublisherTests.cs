/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using System.Net.Http.Json;
using System.Text.Json;
using OpenSource1.Application.Integration;
using OpenSource1.Parte3Tests.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Messaging;

[Collection(Parte3Collection.Name)]
public sealed class RabbitMqPublisherTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task PublisherRegistrado_SinConfiguracionNoConectaNiConfirma()
    {
        await using var lab = new Parte3Database(fixture);
        await using var scope = lab.Services.CreateAsyncScope();
        var publisher = scope.ServiceProvider.GetService<IVentaEventPublisher>();
        Assert.NotNull(publisher);
        // Registration must exist without starting a broker or blocking API readiness.
        // The expanded real-broker tests below own and exercise actual transport delivery.
        await Assert.ThrowsAsync<InvalidOperationException>(() => publisher.PublishConfirmedAsync(
            OutboxStoreTests.Message(), CancellationToken.None));
    }

    internal static ServiceProvider Services(RabbitLab broker)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["RabbitMq:Host"] = "127.0.0.1", ["RabbitMq:Port"] = broker.Port.ToString(),
            ["RabbitMq:Username"] = "axionlab", ["RabbitMq:Password"] = broker.Password,
            ["RabbitMq:VirtualHost"] = "axion"
        }).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(config);
        services.AddLogging();
        OpenSource1.Infrastructure.Data.DependencyInjection.AddApplicationData(services, config);
        return services.BuildServiceProvider();
    }

    internal static async Task DeclareQueue(RabbitLab broker, string queueType = "quorum")
    {
        (await broker.Management.PutAsJsonAsync("exchanges/axion/axion.ventas", new { type = "topic", durable = true })).EnsureSuccessStatusCode();
        (await broker.Management.PutAsJsonAsync("queues/axion/axion.ventas.notificaciones",
            new { durable = true, arguments = new Dictionary<string, object> { ["x-queue-type"] = queueType } })).EnsureSuccessStatusCode();
        (await broker.Management.PostAsJsonAsync("bindings/axion/e/axion.ventas/q/axion.ventas.notificaciones",
            new { routing_key = "venta.realizada.v1", arguments = new { } })).EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task BrokerReal_MensajePersistenteConEventId_SobreviveReinicioYPrimeraConexionFallida()
    {
        await using var broker = new RabbitLab();
        await broker.StartAsync();
        await DeclareQueue(broker);
        await using var services = Services(broker);
        await using var scope = services.CreateAsyncScope();
        var publisher = scope.ServiceProvider.GetService<IVentaEventPublisher>();
        Assert.NotNull(publisher);
        await broker.StopAsync();
        await Assert.ThrowsAsync<InvalidOperationException>(() => publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None));
        await broker.RestartAsync();
        var message = OutboxStoreTests.Message();
        await publisher.PublishConfirmedAsync(message, CancellationToken.None);
        await broker.StopAsync(); await broker.RestartAsync();
        var queued = Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
        Assert.Equal(2, queued.GetProperty("properties").GetProperty("delivery_mode").GetInt32());
        Assert.Equal(message.EventId.ToString(), queued.GetProperty("properties").GetProperty("message_id").GetString());
        var decoded = JsonSerializer.Deserialize<OpenSource1.Application.Integration.Contracts.VentaRealizadaV1>(
            queued.GetProperty("payload").GetString()!, new JsonSerializerOptions(JsonSerializerDefaults.Web));
        Assert.Equal(message, decoded);
        Assert.Empty((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
    }

    [Fact]
    public async Task MandatorySinBinding_YNackPorColaLlena_NuncaConfirman()
    {
        await using var broker = new RabbitLab();
        await broker.StartAsync();
        (await broker.Management.PutAsJsonAsync("exchanges/axion/axion.ventas", new { type = "topic", durable = true })).EnsureSuccessStatusCode();
        await using var services = Services(broker);
        await using var scope = services.CreateAsyncScope();
        var publisher = scope.ServiceProvider.GetService<IVentaEventPublisher>();
        Assert.NotNull(publisher);
        await Assert.ThrowsAsync<InvalidOperationException>(() => publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None));
        // Classic enforces the exact queue bound; quorum intentionally permits overshoot.
        // Persistence/restart is independently exercised against the actual quorum queue above.
        await DeclareQueue(broker, "classic");
        (await broker.Management.PutAsJsonAsync("policies/axion/lab-limit", new Dictionary<string, object>
        {
            ["pattern"] = "^axion.ventas.notificaciones$", ["apply-to"] = "queues", ["priority"] = 100,
            ["definition"] = new Dictionary<string, object> { ["max-length"] = 1, ["overflow"] = "reject-publish" }
        })).EnsureSuccessStatusCode();
        await publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None);
        await Assert.ThrowsAsync<InvalidOperationException>(() => publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None));
        Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
    }

    [Fact]
    public async Task BrokerPausado_TimeoutAcotadoYCancelacionDelCaller_NoConfirman()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        await DeclareQueue(broker);
        await using var services = Services(broker);
        await using var scope = services.CreateAsyncScope();
        var publisher = scope.ServiceProvider.GetRequiredService<IVentaEventPublisher>();
        await broker.PauseAsync(true);
        try
        {
            using var cancel = new CancellationTokenSource(TimeSpan.FromMilliseconds(200));
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), cancel.Token));
            var timer = System.Diagnostics.Stopwatch.StartNew();
            await Assert.ThrowsAsync<InvalidOperationException>(() => publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None));
            Assert.True(timer.Elapsed < TimeSpan.FromSeconds(12), "Publisher timeout must be bounded.");
        }
        finally { await broker.PauseAsync(false); }
        await publisher.PublishConfirmedAsync(OutboxStoreTests.Message(), CancellationToken.None);
        Assert.Single((await broker.GetMessage("axion.ventas.notificaciones")).EnumerateArray());
    }
}
