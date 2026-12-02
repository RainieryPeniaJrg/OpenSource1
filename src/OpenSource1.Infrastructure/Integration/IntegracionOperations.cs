/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Queries;
using OpenSource1.Core.Common;
namespace OpenSource1.Infrastructure.Integration;

public sealed class IntegracionOperations(IDbSession session) : IIntegracionConsultas, IIntegracionReplay
{
    private const string Projection = """
        SELECT o."Id" AS "EventId", o."VentaId", o."FacturaId",
            CASE WHEN n."EventId" IS NOT NULL THEN 'received'
                 WHEN p."Status" IN ('dlq','retry') THEN p."Status"
                 WHEN o."PublishedAtUtc" IS NULL THEN 'pending' ELSE 'published' END AS "Estado",
            o."Attempts", o."OccurredAtUtc", o."PublishedAtUtc", n."CreatedAtUtc" AS "ReceivedAtUtc",
            CASE WHEN o."LastError" IS NOT NULL THEN 'notification_pending' ELSE NULL END AS "SafeError",
            COALESCE(p."ReplayCount",0) AS "ReplayCount"
        FROM "IntegrationOutbox" o
        LEFT JOIN "NotificacionesVenta" n ON n."EventId"=o."Id"
        LEFT JOIN "IntegrationOperations" p ON p."EventId"=o."Id"
        """;
    public async Task<IntegracionPagina> ConsultarAsync(IntegracionFiltro filtro, CancellationToken ct)
    {
        if (filtro.Page < 1 || filtro.PageSize is < 1 or > 100
            || filtro.Estado is not (null or "" or "pending" or "published" or "received" or "retry" or "dlq"))
            throw new ArgumentException("integration_filter_invalid");
        await session.EnsureOpenAsync(ct);
        const string where = """
            WHERE (@VentaId IS NULL OR q."VentaId"=@VentaId)
              AND (@EventId IS NULL OR q."EventId"=@EventId)
              AND (@Estado IS NULL OR q."Estado"=@Estado)
            """;
        var args = new { filtro.VentaId, filtro.EventId,
            Estado = string.IsNullOrEmpty(filtro.Estado) ? null : filtro.Estado,
            Limit = filtro.PageSize, Offset = ((long)filtro.Page - 1) * filtro.PageSize };
        var total = await session.Connection.ExecuteScalarAsync<int>(new CommandDefinition(
            "SELECT count(*) FROM ("+Projection+") q "+where, args, cancellationToken: ct));
        var rows = await session.Connection.QueryAsync<EventRow>(new CommandDefinition(
            "SELECT * FROM ("+Projection+") q "+where+" ORDER BY q.\"OccurredAtUtc\" DESC,q.\"EventId\" LIMIT @Limit OFFSET @Offset",
            args, cancellationToken: ct));
        var items = rows.Select(row => new IntegracionEvento(row.EventId, row.VentaId, row.FacturaId,
            row.Estado, row.Attempts, new DateTimeOffset(row.OccurredAtUtc, TimeSpan.Zero),
            row.PublishedAtUtc is { } published ? new DateTimeOffset(published, TimeSpan.Zero) : null,
            row.ReceivedAtUtc is { } received ? new DateTimeOffset(received, TimeSpan.Zero) : null,
            row.SafeError, row.ReplayCount)).ToList();
        return new(filtro.Page, filtro.PageSize, total, items);
    }

    public async Task<Result> ReintentarAsync(Guid eventId, string actorId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(actorId) || actorId.Length > 128)
            return Result.Fallo(new Error("integracion.actor", "Actor inválido."));
        await using var transaction = await session.BeginTransactionAsync(ct);
        var exists = await session.Connection.QuerySingleOrDefaultAsync<ReplayRow>(new CommandDefinition("""
            SELECT "Id", "LeaseUntilUtc" FROM "IntegrationOutbox" WHERE "Id"=@eventId FOR UPDATE
            """, new { eventId }, session.CurrentTransaction, cancellationToken: ct));
        if (exists is null) return Result.Fallo(new Error("integracion.no_encontrado", "Evento no encontrado."));
        if (exists.LeaseUntilUtc > DateTimeOffset.UtcNow)
            return Result.Fallo(new Error("integracion.conflicto", "El evento se está procesando. Intente más tarde."));
        await session.Connection.ExecuteAsync(new CommandDefinition("""
            UPDATE "IntegrationOutbox" SET "PublishedAtUtc"=NULL,"NextAttemptUtc"=now(),
                "LeaseOwner"=NULL,"LeaseUntilUtc"=NULL,"LastError"=NULL WHERE "Id"=@eventId;
            INSERT INTO "IntegrationOperations" ("EventId","Status","ReplayCount","LastActor","LastReplayAtUtc")
            VALUES (@eventId,'pending',1,@actorId,now())
            ON CONFLICT ("EventId") DO UPDATE SET "Status"='pending', "RetryCount"=0,
                "ReplayCount"="IntegrationOperations"."ReplayCount"+1,
                "LastActor"=@actorId,"LastReplayAtUtc"=now(),"UpdatedAtUtc"=now();
            """, new { eventId, actorId }, session.CurrentTransaction, cancellationToken: ct));
        await session.CommitAsync(ct);
        return Result.Exito();
    }
    private sealed class EventRow
    {
        public Guid EventId { get; set; }
        public Guid VentaId { get; set; }
        public string FacturaId { get; set; } = "";
        public string Estado { get; set; } = "";
        public int Attempts { get; set; }
        public DateTime OccurredAtUtc { get; set; }
        public DateTime? PublishedAtUtc { get; set; }
        public DateTime? ReceivedAtUtc { get; set; }
        public string? SafeError { get; set; }
        public int ReplayCount { get; set; }
    }
    private sealed class ReplayRow
    {
        public Guid Id { get; set; }
        public DateTimeOffset? LeaseUntilUtc { get; set; }
    }
}
