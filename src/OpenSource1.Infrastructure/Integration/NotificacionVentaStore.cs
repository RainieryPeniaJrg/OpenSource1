/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration.Contracts;

namespace OpenSource1.Infrastructure.Integration;

public sealed class NotificacionVentaStore(IDbSession session, TimeProvider clock)
{
    public Task InsertAsync(VentaRealizadaV1 message, CancellationToken ct)
    {
        if (!session.HayTransaccionActiva) throw new InvalidOperationException("notification_transaction_required");
        return session.Connection.ExecuteAsync(new CommandDefinition("""
            INSERT INTO "NotificacionesVenta" ("EventId","VentaId","FacturaId","ClienteId","ClienteFacturarAId","Total","Fecha","CreatedAtUtc")
            VALUES (@EventId,@VentaId,@FacturaId,@ClienteId,@ClienteFacturarAId,@Total,@Fecha,@Now)
            """, new { message.EventId, message.VentaId, message.FacturaId, message.ClienteId,
                message.ClienteFacturarAId, message.Total, message.Fecha, Now = clock.GetUtcNow() },
            session.CurrentTransaction, cancellationToken: ct));
    }
}
