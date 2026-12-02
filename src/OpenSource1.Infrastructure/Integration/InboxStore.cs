/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;

namespace OpenSource1.Infrastructure.Integration;

public sealed class InboxStore(IDbSession session, TimeProvider clock)
{
    public const string Consumer = "ventas.notificaciones.v1";

    public async Task<bool> RegisterAsync(Guid eventId, string hash, CancellationToken ct)
    {
        if (!session.HayTransaccionActiva) throw new InvalidOperationException("inbox_transaction_required");
        var inserted = await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "IntegrationInbox" ("ConsumerName","EventId","PayloadHash","ProcessedAtUtc")
            VALUES (@Consumer,@EventId,@Hash,@Now) ON CONFLICT DO NOTHING
            """, new { Consumer, EventId = eventId, Hash = hash, Now = clock.GetUtcNow() }, session.CurrentTransaction, cancellationToken: ct));
        if (inserted == 1) return true;
        var existing = await session.Connection.ExecuteScalarAsync<string>(new CommandDefinition("""
            SELECT "PayloadHash" FROM "IntegrationInbox" WHERE "ConsumerName"=@Consumer AND "EventId"=@EventId
            """, new { Consumer, EventId = eventId }, session.CurrentTransaction, cancellationToken: ct));
        if (existing != hash) throw new VentaEventInvalidException("event_identity_conflict");
        return false;
    }
}
