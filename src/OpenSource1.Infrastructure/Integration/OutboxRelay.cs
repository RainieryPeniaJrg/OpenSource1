/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Integration;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>At-least-once dispatch; the stable event identity survives every lease/retry.</summary>
public sealed class OutboxRelay(IOutboxStore store, IVentaEventPublisher publisher, TimeProvider clock) : IOutboxRelay
{
    private readonly string owner = "relay-" + Guid.NewGuid().ToString("N");

    public async Task<int> DispatchOnceAsync(CancellationToken ct)
    {
        // A single five-second publication fits within its independently committed lease.
        var claimed = await store.ClaimAsync(1, owner, TimeSpan.FromSeconds(30), ct);
        if (claimed.Count == 0) return 0;
        var item = claimed[0];
        try
        {
            await publisher.PublishConfirmedAsync(item.Message, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (InvalidOperationException)
        {
            var delay = Math.Min(120, Math.Pow(2, Math.Min(item.Attempts, 7))) + Random.Shared.NextDouble();
            await store.RescheduleAsync(item.Id, owner, clock.GetUtcNow().AddSeconds(delay), "messaging_publish_unavailable", ct);
            return 0;
        }
        // A crash/lease loss here deliberately leaves the same event recoverable for republish.
        await store.MarkPublishedAsync(item.Id, owner, ct);
        return 1;
    }
}
