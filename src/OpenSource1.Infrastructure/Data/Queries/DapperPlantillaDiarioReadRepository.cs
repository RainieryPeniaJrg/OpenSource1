/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.DiariosInventario.Plantillas;
using OpenSource1.Application.Features.DiariosInventario.Plantillas.Dtos;

namespace OpenSource1.Infrastructure.Data.Queries;

public sealed class DapperPlantillaDiarioReadRepository(IDbSession session) : IPlantillaDiarioReadRepository
{
    public async Task<IReadOnlyList<PlantillaDiarioResponse>> ListAsync(CancellationToken cancellationToken = default)
    {
        const string sql = """
            SELECT "Id", "Codigo", "Nombre", "Tipo", "SerieId"
            FROM "PlantillasDiario"
            WHERE "IsDeleted" = false
            ORDER BY "Codigo" ASC
            """;

        await session.EnsureOpenAsync(cancellationToken);
        var items = await session.Connection.QueryAsync<PlantillaDiarioResponse>(
            new CommandDefinition(sql, transaction: session.CurrentTransaction, cancellationToken: cancellationToken));
        return items.AsList();
    }
}
