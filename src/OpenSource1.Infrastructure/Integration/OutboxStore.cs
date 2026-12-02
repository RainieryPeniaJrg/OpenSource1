/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;
using Dapper;
using System.Text.Json;
using System.Text;
using System.Text.RegularExpressions;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>Transactional writer and independently committed, fenced dispatch leases.</summary>
public sealed class OutboxStore(IDbSession session, TimeProvider clock) : IOutboxStore
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    public async Task EnqueueAsync(VentaRealizadaV1 message, CancellationToken ct)
    {
        if (!session.HayTransaccionActiva) throw new InvalidOperationException("outbox_transaction_required");
        if (message.EventId == Guid.Empty || message.VentaId == Guid.Empty || message.SchemaVersion != 1
            || message.EventType != "VentaRealizada" || message.Moneda != "DOP" || message.Total < 0
            || string.IsNullOrWhiteSpace(message.FacturaId) || message.FacturaId.Length > 20
            || string.IsNullOrWhiteSpace(message.CorrelationId) || message.CorrelationId.Length > 128)
            throw new ArgumentException("outbox_event_invalid");
        var payload = JsonSerializer.Serialize(message, Json);
        if (Encoding.UTF8.GetByteCount(payload) > 65536) throw new ArgumentException("outbox_payload_too_large");
        await session.EnsureOpenAsync(ct);
        await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "IntegrationOutbox"
                ("Id","VentaId","FacturaId","EventType","SchemaVersion","Payload","OccurredAtUtc","NextAttemptUtc","Attempts")
            VALUES (@EventId,@VentaId,@FacturaId,@EventType,@SchemaVersion,CAST(@Payload AS jsonb),@Fecha,@Now,0)
            """, new { message.EventId, message.VentaId, message.FacturaId, message.EventType,
                message.SchemaVersion, Payload = payload, message.Fecha, Now = clock.GetUtcNow() },
            session.CurrentTransaction, cancellationToken: ct));
    }

    public async Task<IReadOnlyList<OutboxItem>> ClaimAsync(int limit, string owner, TimeSpan lease, CancellationToken ct)
    {
        ValidateOwner(owner);
        if (limit is < 1 or > 100 || lease < TimeSpan.FromSeconds(1) || lease > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(limit));
        if (session.HayTransaccionActiva) throw new InvalidOperationException("outbox_claim_requires_independent_session");
        await session.EnsureOpenAsync(ct);
        var now = clock.GetUtcNow();
        var rows = await session.Connection.QueryAsync<IntegrationOutbox>(new CommandDefinition("""
            WITH ready AS (
                SELECT "Id" FROM "IntegrationOutbox"
                WHERE "PublishedAtUtc" IS NULL AND "NextAttemptUtc" <= @Now
                  AND ("LeaseUntilUtc" IS NULL OR "LeaseUntilUtc" <= @Now)
                ORDER BY "NextAttemptUtc", "Id" LIMIT @Limit FOR UPDATE SKIP LOCKED
            )
            UPDATE "IntegrationOutbox" AS o SET "LeaseOwner"=@Owner, "LeaseUntilUtc"=@Until,
                "Attempts"=o."Attempts"+1
            FROM ready WHERE o."Id"=ready."Id" RETURNING o.*
            """, new { Now = now, Until = now.Add(lease), Limit = limit, Owner = owner }, cancellationToken: ct));
        return rows.Select(r => new OutboxItem(r.Id,
            JsonSerializer.Deserialize<VentaRealizadaV1>(r.Payload, Json) ?? throw new InvalidOperationException("outbox_payload_invalid"),
            r.Attempts, r.OccurredAtUtc)).ToArray();
    }

    public async Task MarkPublishedAsync(Guid id, string owner, CancellationToken ct)
    {
        ValidateOwner(owner);
        await session.EnsureOpenAsync(ct);
        var changed = await session.Connection.ExecuteAsync(new CommandDefinition("""
            UPDATE "IntegrationOutbox" SET "PublishedAtUtc"=@Now,"LeaseOwner"=NULL,"LeaseUntilUtc"=NULL,"LastError"=NULL
            WHERE "Id"=@Id AND "LeaseOwner"=@Owner AND "LeaseUntilUtc">@Now AND "PublishedAtUtc" IS NULL
            """, new { Id = id, Owner = owner, Now = clock.GetUtcNow() }, cancellationToken: ct));
        if (changed != 1) throw new InvalidOperationException("outbox_lease_lost");
    }

    public async Task RescheduleAsync(Guid id, string owner, DateTimeOffset nextAttempt, string safeError, CancellationToken ct)
    {
        ValidateOwner(owner);
        // Only classified error codes can reach persistent diagnostics; never a transport exception/URI/payload.
        if (!Regex.IsMatch(safeError, "\\A[a-z0-9_.:-]{1,128}\\z", RegexOptions.CultureInvariant))
            throw new ArgumentException("outbox_error_code_invalid");
        await session.EnsureOpenAsync(ct);
        var changed = await session.Connection.ExecuteAsync(new CommandDefinition("""
            UPDATE "IntegrationOutbox" SET "NextAttemptUtc"=@Next,"LastError"=@Error,"LeaseOwner"=NULL,"LeaseUntilUtc"=NULL
            WHERE "Id"=@Id AND "LeaseOwner"=@Owner AND "LeaseUntilUtc">@Now AND "PublishedAtUtc" IS NULL
            """, new { Id = id, Owner = owner, Now = clock.GetUtcNow(), Next = nextAttempt.ToUniversalTime(), Error = safeError }, cancellationToken: ct));
        if (changed != 1) throw new InvalidOperationException("outbox_lease_lost");
    }

    private static void ValidateOwner(string owner)
    {
        if (string.IsNullOrWhiteSpace(owner) || owner.Length > 128) throw new ArgumentException("outbox_owner_invalid");
    }
}
