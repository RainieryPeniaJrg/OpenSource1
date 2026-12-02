/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.FacturasVenta.Borradores;

namespace OpenSource1.Infrastructure.Data.Queries;

public sealed class FacturaVentaBorradorDatos(IDbSession session) : IFacturaVentaBorradorDatos
{
    public async Task<int> BorrarLineasAsync(Guid facturaVentaBorradorId, string usuario, CancellationToken cancellationToken = default)
    {
        await session.EnsureOpenAsync(cancellationToken);
        if (session.CurrentTransaction is null)
        {
            throw new InvalidOperationException("Borrar las líneas de un borrador de factura requiere una transacción activa.");
        }

        // Mismas columnas que el borrado lógico de UnitOfWork (IsDeleted/DeletedAtUtc/DeletedBy); xmin cambia solo.
        const string sql = """
            UPDATE "LineasFacturaVentaBorrador" SET "IsDeleted" = true, "DeletedAtUtc" = @Ahora, "DeletedBy" = @Usuario
            WHERE "FacturaVentaBorradorId" = @Id AND "IsDeleted" = false
            """;

        return await session.Connection.ExecuteAsync(new CommandDefinition(
            sql, new { Id = facturaVentaBorradorId, Ahora = DateTimeOffset.UtcNow, Usuario = usuario },
            session.CurrentTransaction, cancellationToken: cancellationToken));
    }

    public async Task BloquearSociosAsync(IEnumerable<Guid> socioNegocioIds, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(socioNegocioIds);
        await session.EnsureOpenAsync(cancellationToken);
        if (session.CurrentTransaction is null)
        {
            throw new InvalidOperationException("Bloquear los socios de un borrador de factura requiere una transacción activa.");
        }

        await session.Connection.ExecuteAsync(new CommandDefinition(
            """SELECT 1 FROM "SociosNegocio" WHERE "Id" = ANY(@Ids) ORDER BY "Id" FOR SHARE""",
            new { Ids = socioNegocioIds.Distinct().Order().ToArray() }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }
}
