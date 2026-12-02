/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;
using Dapper;
using System.Text;
using System.Text.Json;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>The reservation, immutable reply and business sale share the caller's transaction.</summary>
public sealed class VentaIdempotencyStore(IDbSession session, TimeProvider clock) : IVentaIdempotencyStore
{
    public async Task<IdempotencyReservation> ReserveAsync(string actor, string operation, string key, string requestHash, CancellationToken ct)
    {
        await RequireTransaction(ct);
        ValidateScope(actor, operation, key);
        if (requestHash.Length != 64 || !requestHash.All(Uri.IsHexDigit)) throw new ArgumentException("idempotency_hash_invalid");
        var args = new { Actor = actor, Operation = operation, Key = key, Hash = requestHash, Now = clock.GetUtcNow() };
        // A conflicting uncommitted insert waits for its owner. A separate SELECT command then sees
        // that commit under READ COMMITTED; combining both into one statement could use an old snapshot.
        var inserted = await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "VentaIdempotency" ("ActorId","Operation","Key","RequestHash","CreatedAtUtc")
            VALUES (@Actor,@Operation,@Key,@Hash,@Now)
            ON CONFLICT ("ActorId","Operation","Key") DO NOTHING
            """, args, session.CurrentTransaction, cancellationToken: ct));
        var row = await session.Connection.QuerySingleAsync<VentaIdempotency>(new CommandDefinition("""
            SELECT * FROM "VentaIdempotency" WHERE "ActorId"=@Actor AND "Operation"=@Operation AND "Key"=@Key FOR UPDATE
            """, args, session.CurrentTransaction, cancellationToken: ct));
        if (!string.Equals(row.RequestHash, requestHash, StringComparison.Ordinal)) return new(true, null, null, null);
        if (inserted == 0 && row.StatusCode is null) throw new InvalidOperationException("idempotency_incomplete_reservation");
        return new(false, row.StatusCode, row.Body, row.Location);
    }

    public async Task CompleteAsync(string actor, string operation, string key, Guid ventaId, int status, string body, string location, CancellationToken ct)
    {
        await RequireTransaction(ct);
        ValidateScope(actor, operation, key);
        if (status != 201 || ventaId == Guid.Empty || Encoding.UTF8.GetByteCount(body) > 65536
            || location.Length > 256 || !location.StartsWith("/api/facturas/", StringComparison.Ordinal))
            throw new ArgumentException("idempotency_reply_invalid");
        using var document = JsonDocument.Parse(body);
        var changed = await session.Connection.ExecuteAsync(new CommandDefinition("""
            UPDATE "VentaIdempotency" SET "VentaId"=@VentaId,"StatusCode"=@Status,"Body"=@Body,"Location"=@Location
            WHERE "ActorId"=@Actor AND "Operation"=@Operation AND "Key"=@Key AND "StatusCode" IS NULL
            """, new { Actor = actor, Operation = operation, Key = key, VentaId = ventaId, Status = status, Body = body, Location = location },
            session.CurrentTransaction, cancellationToken: ct));
        if (changed != 1) throw new InvalidOperationException("idempotency_reservation_required");
    }

    private async Task RequireTransaction(CancellationToken ct)
    {
        if (!session.HayTransaccionActiva) throw new InvalidOperationException("idempotency_transaction_required");
        await session.EnsureOpenAsync(ct);
    }

    private static void ValidateScope(string actor, string operation, string key)
    {
        if (string.IsNullOrWhiteSpace(actor) || actor.Length > 128 || string.IsNullOrWhiteSpace(operation) || operation.Length > 32
            || string.IsNullOrWhiteSpace(key) || key.Length > 128) throw new ArgumentException("idempotency_scope_invalid");
    }
}
