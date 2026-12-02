/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.FechasRegistro;
using OpenSource1.Application.Features.FechasRegistro.Dtos;
using OpenSource1.Core.Entities;

namespace OpenSource1.Infrastructure.Data.Queries;

public sealed class DapperFechasRegistroReadRepository(IDbSession session) : IFechasRegistroReadRepository
{
    private const string ColumnasUsuario = """
        "Id", "UsuarioId", "NombreUsuario", "PermitirRegistroDesde", "PermitirRegistroHasta",
        "CreatedAtUtc", "UpdatedAtUtc", "CreatedBy", "UpdatedBy"
        """;

    public async Task<FechasRegistroGeneralResponse?> GetGeneralAsync(CancellationToken cancellationToken = default)
    {
        const string sql = """
            SELECT "PermitirRegistroDesde", "PermitirRegistroHasta", "UpdatedAtUtc", "UpdatedBy"
            FROM "ConfiguracionesRegistro"
            WHERE "Id" = @Id AND "IsDeleted" = false
            """;

        await session.EnsureOpenAsync(cancellationToken);
        return await session.Connection.QuerySingleOrDefaultAsync<FechasRegistroGeneralResponse>(new CommandDefinition(
            sql, new { Id = ConfiguracionRegistroIds.General }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }

    public async Task<IReadOnlyList<FechasRegistroUsuarioResponse>> ListUsuariosAsync(CancellationToken cancellationToken = default)
    {
        const string sql = $"""
            SELECT {ColumnasUsuario}
            FROM "ConfiguracionesRegistroUsuario"
            WHERE "IsDeleted" = false
            ORDER BY "NombreUsuario" ASC, "Id" ASC
            """;

        await session.EnsureOpenAsync(cancellationToken);
        var filas = await session.Connection.QueryAsync<FechasRegistroUsuarioResponse>(new CommandDefinition(
            sql, transaction: session.CurrentTransaction, cancellationToken: cancellationToken));
        return [.. filas];
    }

    public async Task<FechasRegistroUsuarioResponse?> GetUsuarioByIdAsync(Guid id, CancellationToken cancellationToken = default)
    {
        const string sql = $"""
            SELECT {ColumnasUsuario}
            FROM "ConfiguracionesRegistroUsuario"
            WHERE "Id" = @Id AND "IsDeleted" = false
            """;

        await session.EnsureOpenAsync(cancellationToken);
        return await session.Connection.QuerySingleOrDefaultAsync<FechasRegistroUsuarioResponse>(new CommandDefinition(
            sql, new { Id = id }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }
}
