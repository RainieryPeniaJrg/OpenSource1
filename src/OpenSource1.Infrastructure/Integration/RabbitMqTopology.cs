/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.Configuration;
using RabbitMQ.Client;

namespace OpenSource1.Infrastructure.Integration;

public static class RabbitMqTopology
{
    public const string Exchange = "axion.ventas";
    public const string RoutingKey = "venta.realizada.v1";
    public const string Queue = "axion.ventas.notificaciones";
    public const string DeadExchange = "axion.ventas.dlx";
    public const string DeadQueue = Queue + ".dlq";
    public static readonly int[] RetryMilliseconds = [5000, 30000, 120000];

    public static async Task EnsureAsync(IConfiguration configuration, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        await using var connection = await RabbitMqOptions.Read(configuration).Factory().CreateConnectionAsync(deadline.Token);
        await using var channel = await connection.CreateChannelAsync(cancellationToken: deadline.Token);
        await channel.ExchangeDeclareAsync(Exchange, ExchangeType.Topic, durable: true, cancellationToken: deadline.Token);
        await channel.ExchangeDeclareAsync(DeadExchange, ExchangeType.Direct, durable: true, cancellationToken: deadline.Token);
        await channel.QueueDeclareAsync(DeadQueue, true, false, false, Quorum(), cancellationToken: deadline.Token);
        await channel.QueueBindAsync(DeadQueue, DeadExchange, "failed", cancellationToken: deadline.Token);
        var primary = DeadLetter(DeadExchange, "failed");
        primary["x-delivery-limit"] = 20;
        await channel.QueueDeclareAsync(Queue, true, false, false, primary, cancellationToken: deadline.Token);
        await channel.QueueBindAsync(Queue, Exchange, RoutingKey, cancellationToken: deadline.Token);
        for (var i = 0; i < RetryMilliseconds.Length; i++)
        {
            var args = DeadLetter(Exchange, RoutingKey);
            args["x-message-ttl"] = RetryMilliseconds[i];
            await channel.QueueDeclareAsync(Queue + $".retry.{i + 1}", true, false, false, args, cancellationToken: deadline.Token);
        }
    }

    private static Dictionary<string, object?> Quorum() => new()
    {
        ["x-queue-type"] = "quorum", ["x-overflow"] = "reject-publish", ["x-max-length"] = 10000
    };

    private static Dictionary<string, object?> DeadLetter(string exchange, string key)
    {
        var args = Quorum();
        args["x-dead-letter-strategy"] = "at-least-once";
        args["x-dead-letter-exchange"] = exchange;
        args["x-dead-letter-routing-key"] = key;
        return args;
    }
}
