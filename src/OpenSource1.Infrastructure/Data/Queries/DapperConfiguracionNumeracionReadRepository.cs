/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.ConfiguracionNumeracion;
using OpenSource1.Application.Features.ConfiguracionNumeracion.Dtos;
using OpenSource1.Core.Enums;

namespace OpenSource1.Infrastructure.Data.Queries;

public sealed class DapperConfiguracionNumeracionReadRepository(IDbSession session) : IConfiguracionNumeracionReadRepository
{
    public async Task<IReadOnlyList<ConfiguracionNumeracionResponse>> ListAsync(CancellationToken cancellationToken = default)
    {
        await session.EnsureOpenAsync(cancellationToken);
        var filas = await session.Connection.QueryAsync<Fila>(new CommandDefinition(
            """
            SELECT c."TipoDocumento", c."SerieId", s."Codigo" AS "SerieCodigo", s."Descripcion" AS "SerieDescripcion",
                   s."Activa" AS "SerieActiva", c.xmin::text::bigint AS "Xmin"
            FROM "ConfiguracionesNumeracion" c JOIN "Series" s ON s."Id" = c."SerieId"
            WHERE c."IsDeleted" = false
            ORDER BY c."TipoDocumento"
            """,
            transaction: session.CurrentTransaction, cancellationToken: cancellationToken));
        return [.. filas.Select(f => new ConfiguracionNumeracionResponse
        {
            TipoDocumento = (TipoDocumentoSerie)f.TipoDocumento,
            SerieId = f.SerieId,
            SerieCodigo = f.SerieCodigo,
            SerieDescripcion = f.SerieDescripcion,
            SerieActiva = f.SerieActiva,
            Xmin = f.Xmin,
        })];
    }

    private sealed record Fila(short TipoDocumento, Guid SerieId, string SerieCodigo, string SerieDescripcion, bool SerieActiva, long Xmin);
}
