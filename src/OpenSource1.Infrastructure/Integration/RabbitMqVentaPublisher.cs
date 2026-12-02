/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;
using RabbitMQ.Client;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>One bounded confirmed publication. Recovery belongs to durable outbox dispatch.</summary>
public sealed class RabbitMqVentaPublisher(IConfiguration config) : IVentaEventPublisher
{
    public async Task PublishConfirmedAsync(VentaRealizadaV1 message, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(5));
        try
        {
            await using var connection = await RabbitMqOptions.Read(config).Factory().CreateConnectionAsync(deadline.Token);
            await using var channel = await connection.CreateChannelAsync(
                new CreateChannelOptions(publisherConfirmationsEnabled: true, publisherConfirmationTrackingEnabled: true), deadline.Token);
            var properties = new BasicProperties
            {
                Persistent = true, ContentType = "application/json", Type = "VentaRealizada.v1",
                MessageId = message.EventId.ToString(), CorrelationId = message.CorrelationId
            };
            await channel.BasicPublishAsync(RabbitMqTopology.Exchange, RabbitMqTopology.RoutingKey, mandatory: true,
                properties, JsonSerializer.SerializeToUtf8Bytes(message, OutboxStore.Json), deadline.Token);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception) { throw new InvalidOperationException("messaging_publish_unavailable"); }
    }
}
