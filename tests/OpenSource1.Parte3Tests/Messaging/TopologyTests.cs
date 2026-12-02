/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Messaging;

[Collection(Parte3Collection.Name)]
public sealed class TopologyTests
{
    [Fact]
    public async Task TopologiaReal_ColasQuorumDurablesYRetryAtLeastOnce_DeclaracionRepetidaSegura()
    {
        await using var broker = new RabbitLab(); await broker.StartAsync();
        var config = new Microsoft.Extensions.Configuration.ConfigurationBuilder()
            .AddInMemoryCollection(OutboxRelayTests.Settings(broker)).Build();
        await RabbitMqTopology.EnsureAsync(config, CancellationToken.None);
        await RabbitMqTopology.EnsureAsync(config, CancellationToken.None);
        foreach (var name in new[] { "axion.ventas.notificaciones", "axion.ventas.notificaciones.dlq",
            "axion.ventas.notificaciones.retry.1", "axion.ventas.notificaciones.retry.2", "axion.ventas.notificaciones.retry.3" })
        {
            var queue = await broker.Management.GetFromJsonAsync<JsonElement>("queues/axion/" + name);
            Assert.True(queue.GetProperty("durable").GetBoolean());
            Assert.Equal("quorum", queue.GetProperty("type").GetString());
            if (name.Contains("retry"))
            {
                var args = queue.GetProperty("arguments");
                Assert.Equal("at-least-once", args.GetProperty("x-dead-letter-strategy").GetString());
                Assert.Equal("reject-publish", args.GetProperty("x-overflow").GetString());
                Assert.Equal("axion.ventas", args.GetProperty("x-dead-letter-exchange").GetString());
                Assert.Equal("venta.realizada.v1", args.GetProperty("x-dead-letter-routing-key").GetString());
                Assert.Equal(name.EndsWith('1') ? 5000 : name.EndsWith('2') ? 30000 : 120000,
                    args.GetProperty("x-message-ttl").GetInt32());
            }
        }
        var nodes = await broker.Management.GetFromJsonAsync<JsonElement>("feature-flags");
        Assert.Contains(nodes.EnumerateArray(), item => item.GetProperty("name").GetString() == "stream_queue"
            && item.GetProperty("state").GetString() == "enabled");
    }
}
