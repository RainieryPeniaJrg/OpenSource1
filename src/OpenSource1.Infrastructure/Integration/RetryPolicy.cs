/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Collections;
using System.Text;
using OpenSource1.Application.Integration;
using RabbitMQ.Client;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>Only the three configured broker-expired retry queues advance an attempt.</summary>
public static class RetryPolicy
{
    public const string AttemptHeader = "x-axion-retry";

    public static int ReadAttempts(IReadOnlyBasicProperties properties)
    {
        var headers = properties.Headers;
        var attempt = 0;
        if (headers is not null && headers.TryGetValue(AttemptHeader, out var value))
        {
            if (value is not (byte or sbyte or short or ushort or int or uint or long)
                || Convert.ToInt64(value) is < 0 or > 3)
                throw new VentaEventInvalidException("retry_header_invalid");
            attempt = Convert.ToInt32(value);
        }
        var hasRetryHistory = false;
        var currentQueueExpired = false;
        if (headers is not null && headers.TryGetValue("x-death", out var history) && history is IEnumerable deaths)
        {
            foreach (var entry in deaths)
            {
                if (entry is not IDictionary<string, object?> death) continue;
                death.TryGetValue("queue", out var queueValue);
                var queue = Text(queueValue);
                if (!Enumerable.Range(1, 3).Any(i => queue == RabbitMqTopology.Queue + $".retry.{i}")) continue;
                death.TryGetValue("reason", out var reason);
                death.TryGetValue("count", out var repetitions);
                if (Text(reason) != "expired"
                    || repetitions is not long count || count < 1 || count > 3)
                    throw new VentaEventInvalidException("retry_history_invalid");
                hasRetryHistory = true;
                if (queue == RabbitMqTopology.Queue + $".retry.{attempt}") currentQueueExpired = true;
            }
        }
        // RabbitMQ 4 does not interpret client-republished x-death as cumulative history.
        // Our bounded counter advances; broker history proves only the current TTL hop.
        if (attempt == 0 ? hasRetryHistory : !currentQueueExpired)
            throw new VentaEventInvalidException("retry_history_invalid");
        return attempt;
    }

    private static string? Text(object? value) => value switch
    {
        byte[] bytes => Encoding.UTF8.GetString(bytes),
        string text => text,
        _ => null
    };
}
