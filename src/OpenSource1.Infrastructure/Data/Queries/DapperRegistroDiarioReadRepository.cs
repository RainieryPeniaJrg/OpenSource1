/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.DiariosInventario.Registros;
using OpenSource1.Application.Features.DiariosInventario.Registros.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Infrastructure.Data.Queries;

/// <summary>Listado de registros de diario (append-only), del más reciente al más antiguo por <c>Id</c>.</summary>
public sealed class DapperRegistroDiarioReadRepository(IDbSession session) : IRegistroDiarioReadRepository
{
    public async Task<Result<PagedResult<RegistroDiarioResponse>>> ListAsync(
        Guid? loteDiarioId, PageRequest paginacion, CancellationToken cancellationToken = default)
    {
        var pagina = paginacion.Normalizar();
        var parameters = new DynamicParameters();
        var whereSql = string.Empty;
        if (loteDiarioId is { } loteId)
        {
            whereSql = """WHERE r."LoteDiarioId" = @LoteDiarioId""";
            parameters.Add("LoteDiarioId", loteId);
        }

        parameters.Add("TamanoPagina", pagina.TamanoPagina);
        parameters.Add("Offset", pagina.Offset);

        var countSql = $"""SELECT COUNT(*) FROM "RegistrosDiario" r {whereSql}""";

        // LEFT JOIN sin filtro de IsDeleted: un registro sigue mostrando el código de su lote aunque este se borre.
        var direccion = pagina.Descendente ? "DESC" : "ASC";
        var pageSql = $"""
            SELECT r."Id", r."NumeroRegistro", r."LoteDiarioId", l."Codigo" AS "LoteDiarioCodigo",
                   r."DesdeMovimientoProducto", r."HastaMovimientoProducto", r."Lineas", r."FechaCreacion", r."CreadoPor"
            FROM "RegistrosDiario" r
            LEFT JOIN "LotesDiario" l ON l."Id" = r."LoteDiarioId"
            {whereSql}
            ORDER BY r."Id" {direccion}
            LIMIT @TamanoPagina OFFSET @Offset
            """;

        await session.EnsureOpenAsync(cancellationToken);

        var total = await session.Connection.ExecuteScalarAsync<long>(
            new CommandDefinition(countSql, parameters, session.CurrentTransaction, cancellationToken: cancellationToken));
        var items = await session.Connection.QueryAsync<RegistroDiarioResponse>(
            new CommandDefinition(pageSql, parameters, session.CurrentTransaction, cancellationToken: cancellationToken));

        return Result<PagedResult<RegistroDiarioResponse>>.Exito(
            new PagedResult<RegistroDiarioResponse>(items.AsList(), pagina.Pagina, pagina.TamanoPagina, total));
    }
}
