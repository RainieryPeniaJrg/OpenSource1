/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.DiariosInventario.Lotes;

namespace OpenSource1.Infrastructure.Data.Queries;

public sealed class LoteDiarioBloqueoService(IDbSession session) : ILoteDiarioBloqueoService
{
    public async Task<bool?> BloquearYObtenerEstadoAsync(Guid loteDiarioId, CancellationToken cancellationToken = default)
    {
        await session.EnsureOpenAsync(cancellationToken);

        // Requiere transacción activa: FOR UPDATE sin transacción no retiene el bloqueo más allá del statement
        // (mismo motivo que GeneradorNumeroDocumento).
        if (session.CurrentTransaction is null)
        {
            throw new InvalidOperationException("Bloquear un lote de diario requiere una transacción activa.");
        }

        const string sql = """
            SELECT "Bloqueado" FROM "LotesDiario" WHERE "Id" = @Id AND "IsDeleted" = false FOR UPDATE
            """;

        return await session.Connection.QuerySingleOrDefaultAsync<bool?>(
            new CommandDefinition(sql, new { Id = loteDiarioId }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }
}
