/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Integration.Contracts;

namespace OpenSource1.Application.Integration;

public interface IOutboxStore
{
    Task<IReadOnlyList<OutboxItem>> ClaimAsync(int limit, string owner, TimeSpan lease, CancellationToken ct);
    Task MarkPublishedAsync(Guid id, string owner, CancellationToken ct);
    Task RescheduleAsync(Guid id, string owner, DateTimeOffset nextAttempt, string safeError, CancellationToken ct);
}

public interface IVentaEventPublisher
{
    Task PublishConfirmedAsync(VentaRealizadaV1 message, CancellationToken ct);
}
