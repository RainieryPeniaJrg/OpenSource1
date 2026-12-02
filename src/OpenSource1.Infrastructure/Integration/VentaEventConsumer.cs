/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;
using RabbitMQ.Client;
using RabbitMQ.Client.Events;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>One serial bounded subscription. Host recreates it after connection loss.</summary>
public sealed class VentaEventConsumer(IConfiguration configuration, IServiceScopeFactory scopes) : IVentaEventConsumer
{
    public async Task RunAsync(CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var factory = RabbitMqOptions.Read(configuration).Factory();
        factory.ConsumerDispatchConcurrency = 1;
        await using var connection = await factory.CreateConnectionAsync(ct);
        await using var channel = await connection.CreateChannelAsync(new CreateChannelOptions(true, true), ct);
        await channel.BasicQosAsync(0, 10, false, ct);
        var stopped = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        connection.ConnectionShutdownAsync += (_, _) =>
        {
            stopped.TrySetException(new IOException("consumer_connection_closed"));
            return Task.CompletedTask;
        };
        channel.ChannelShutdownAsync += (_, _) =>
        {
            stopped.TrySetException(new IOException("consumer_channel_closed"));
            return Task.CompletedTask;
        };
        var consumer = new AsyncEventingBasicConsumer(channel);
        consumer.UnregisteredAsync += (_, _) =>
        {
            stopped.TrySetException(new IOException("consumer_subscription_cancelled"));
            return Task.CompletedTask;
        };
        consumer.ReceivedAsync += async (_, delivery) =>
        {
            try { await HandleAsync(channel, delivery, ct); }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { stopped.TrySetResult(); }
            catch (Exception) { stopped.TrySetException(new IOException("consumer_delivery_unavailable")); }
        };
        using var cancel = ct.Register(() => stopped.TrySetResult());
        await channel.BasicConsumeAsync(RabbitMqTopology.Queue, autoAck: false, consumer, cancellationToken: ct);
        await stopped.Task;
        // Disposing the channel/connection requeues any delivery not explicitly acknowledged.
    }

    private async Task HandleAsync(IChannel channel, BasicDeliverEventArgs delivery, CancellationToken ct)
    {
        var body = delivery.Body.ToArray(); // RabbitMQ owns the callback memory; never retain it.
        var attempts = 0;
        string? failure = null;
        var permanent = false;
        Guid? eventId = null;
        try
        {
            attempts = RetryPolicy.ReadAttempts(delivery.BasicProperties);
            if (body.Length > 65536) throw new VentaEventInvalidException("event_too_large");
            var message = JsonSerializer.Deserialize<VentaRealizadaV1>(body, OutboxStore.Json);
            if (message is not null && message.EventId != Guid.Empty) eventId = message.EventId;
            VentaEventProcessor.Validate(message);
            if (!string.IsNullOrEmpty(delivery.BasicProperties.MessageId)
                && delivery.BasicProperties.MessageId != message!.EventId.ToString())
                throw new VentaEventInvalidException("event_message_id_conflict");
            await using var scope = scopes.CreateAsyncScope();
            await scope.ServiceProvider.GetRequiredService<IVentaEventProcessor>().ProcessAsync(message!, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception error) when (error is JsonException or VentaEventInvalidException or NotSupportedException)
        {
            permanent = true;
            failure = "event_contract_invalid";
        }
        catch (Exception) { failure = "event_processing_unavailable"; }

        ct.ThrowIfCancellationRequested();
        if (failure is not null)
        {
            var target = permanent || attempts >= 3
                ? RabbitMqTopology.DeadQueue : RabbitMqTopology.Queue + $".retry.{attempts + 1}";
            var headers = delivery.BasicProperties.Headers is null
                ? new Dictionary<string, object?>() : new Dictionary<string, object?>(delivery.BasicProperties.Headers);
            headers[RetryPolicy.AttemptHeader] = permanent || attempts >= 3 ? attempts : attempts + 1;
            headers["x-axion-error"] = failure;
            var properties = new BasicProperties
            {
                Persistent = true, ContentType = delivery.BasicProperties.ContentType,
                Type = delivery.BasicProperties.Type, MessageId = delivery.BasicProperties.MessageId,
                CorrelationId = delivery.BasicProperties.CorrelationId, Headers = headers
            };
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(5));
            try
            {
                // Default exchange routes exactly to the durable target queue. Original stays unacked until confirm.
                await channel.BasicPublishAsync("", target, mandatory: true, properties, body, deadline.Token);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
            catch (Exception)
            {
                // Do not ACK on return/NACK/timeout. Bound requeue rate if the target is unavailable.
                await Task.Delay(TimeSpan.FromSeconds(5), ct);
                await channel.BasicNackAsync(delivery.DeliveryTag, multiple: false, requeue: true, ct);
                return;
            }
            if (eventId is { } knownEvent)
            {
                await using var journalScope = scopes.CreateAsyncScope();
                await journalScope.ServiceProvider.GetRequiredService<IntegrationDeliveryJournal>().RecordAsync(
                    knownEvent, target == RabbitMqTopology.DeadQueue ? "dlq" : "retry",
                    permanent || attempts >= 3 ? attempts : attempts + 1, ct);
            }
        }
        ct.ThrowIfCancellationRequested();
        await channel.BasicAckAsync(delivery.DeliveryTag, multiple: false, ct);
    }
}
