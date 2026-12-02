/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data;
using System.Data.Common;
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.Notificaciones;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>Local explicit transactions; does not join or change another module's transaction.</summary>
public sealed class NotificacionesLecturaStore(IDbSession session, TimeProvider clock) : INotificacionesLecturas
{
    private async Task Prepare(string userId, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (string.IsNullOrWhiteSpace(userId)) throw new ArgumentException("notification_reader_invalid", nameof(userId));
        if (session.CurrentTransaction is not null || session.HayTransaccionActiva || System.Transactions.Transaction.Current is not null)
            throw new InvalidOperationException("notification_unexpected_transaction");
        await session.EnsureOpenAsync(ct);
    }
    private const string From = """
        FROM "NotificacionesVenta" n
        LEFT JOIN "NotificacionesVentaLecturas" r ON r."EventId"=n."EventId" AND r."UserId"=@UserId
        """;
    public async Task<NotificacionesPagina> ConsultarAsync(string userId, NotificacionesFiltro filtro, CancellationToken ct)
    {
        if (filtro.Pagina < 1 || filtro.TamanoPagina is < 1 or > 100) throw new ArgumentException("notification_filter_invalid", nameof(filtro));
        await Prepare(userId, ct);
        await using var tx = await session.Connection.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
        var args = new { UserId = userId, filtro.SoloNoLeidas, Limit = filtro.TamanoPagina, Offset = ((long)filtro.Pagina - 1) * filtro.TamanoPagina };
        const string where = " WHERE (NOT @SoloNoLeidas OR r.\"EventId\" IS NULL) ";
        var count = await session.Connection.ExecuteScalarAsync<long>(new CommandDefinition("SELECT COUNT(*) " + From + where, args, tx, cancellationToken: ct));
        var rows = await session.Connection.QueryAsync<NoticeRow>(new CommandDefinition("""
            SELECT n."EventId",n."VentaId",n."FacturaId",n."Total",n."Fecha",n."CreatedAtUtc",r."LeidaAtUtc"
            """ + From + where + " ORDER BY n.\"CreatedAtUtc\" DESC,n.\"EventId\" DESC LIMIT @Limit OFFSET @Offset", args, tx, cancellationToken: ct));
        var items = rows.Select(r => new NotificacionItem(r.EventId, r.VentaId, r.FacturaId, r.Total, "DOP",
            new DateTimeOffset(r.Fecha, TimeSpan.Zero), new DateTimeOffset(r.CreatedAtUtc, TimeSpan.Zero), r.LeidaAtUtc.HasValue,
            r.LeidaAtUtc is { } read ? new DateTimeOffset(read, TimeSpan.Zero) : null)).ToArray();
        await tx.CommitAsync(ct);
        return new(items, filtro.Pagina, filtro.TamanoPagina, count, count / filtro.TamanoPagina + (count % filtro.TamanoPagina == 0 ? 0 : 1));
    }
    public async Task<NotificacionesResumen> ResumenAsync(string userId, CancellationToken ct)
    {
        await Prepare(userId, ct);
        var count = await session.Connection.ExecuteScalarAsync<long>(new CommandDefinition(
            "SELECT COUNT(*) " + From + " WHERE r.\"EventId\" IS NULL", new { UserId = userId }, cancellationToken: ct));
        return new(count);
    }
    public async Task<LecturaResultado> MarcarAsync(string userId, Guid eventId, CancellationToken ct)
    {
        if (eventId == Guid.Empty) throw new ArgumentException("notification_event_invalid", nameof(eventId));
        await Prepare(userId, ct);
        await using var tx = await session.Connection.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
        var exists = await session.Connection.ExecuteScalarAsync<bool>(new CommandDefinition(
            "SELECT EXISTS(SELECT 1 FROM \"NotificacionesVenta\" WHERE \"EventId\"=@EventId)", new { EventId = eventId }, tx, cancellationToken: ct));
        if (!exists) return LecturaResultado.NoExiste; // Dispose rolls back the local transaction.
        await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "NotificacionesVentaLecturas" ("UserId","EventId","LeidaAtUtc") VALUES (@UserId,@EventId,@Now)
            ON CONFLICT ("UserId","EventId") DO NOTHING
            """, new { UserId = userId, EventId = eventId, Now = clock.GetUtcNow().ToUniversalTime() }, tx, cancellationToken: ct));
        await tx.CommitAsync(ct);
        return LecturaResultado.Registrada;
    }
    public async Task MarcarTodasAsync(string userId, CancellationToken ct)
    {
        await Prepare(userId, ct);
        await using var tx = await session.Connection.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
        // One global MVCC statement snapshot. No page/filter/time/HTTP watermark.
        await session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "NotificacionesVentaLecturas" ("UserId","EventId","LeidaAtUtc")
            SELECT @UserId,"EventId",@Now FROM "NotificacionesVenta"
            ON CONFLICT ("UserId","EventId") DO NOTHING
            """, new { UserId = userId, Now = clock.GetUtcNow().ToUniversalTime() }, tx, cancellationToken: ct));
        await tx.CommitAsync(ct);
    }
    private sealed class NoticeRow
    {
        public Guid EventId { get; set; }
        public Guid VentaId { get; set; }
        public string FacturaId { get; set; } = "";
        public decimal Total { get; set; }
        public DateTime Fecha { get; set; }
        public DateTime CreatedAtUtc { get; set; }
        public DateTime? LeidaAtUtc { get; set; }
    }
}
