/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
namespace OpenSource1.Infrastructure.Integration;

/// <summary>Operational state only; never writes financial or inventory books.</summary>
public sealed class IntegrationDeliveryJournal(IDbSession session)
{
    public async Task RecordAsync(Guid eventId, string status, int attempts, CancellationToken ct)
    {
        if (status is not ("retry" or "dlq") || attempts is < 0 or > 3)
            throw new ArgumentException("delivery_state_invalid");
        await session.EnsureOpenAsync(ct);
        await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "IntegrationOperations" ("EventId","Status","RetryCount")
            SELECT @eventId,@status,@attempts
            WHERE EXISTS (SELECT 1 FROM "IntegrationOutbox" WHERE "Id"=@eventId)
            ON CONFLICT ("EventId") DO UPDATE SET "Status"=@status,"RetryCount"=@attempts,"UpdatedAtUtc"=now();
            """, new { eventId, status, attempts }, cancellationToken: ct));
    }
}
