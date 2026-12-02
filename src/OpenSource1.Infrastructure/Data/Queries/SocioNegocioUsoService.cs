/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.SociosNegocio;

namespace OpenSource1.Infrastructure.Data.Queries;

/// <summary>
/// Guarda de uso de socios de negocio (Task 6.4). En uso si es vender-a o facturar-a de un borrador de factura o de nota de crédito
/// (Task 8.6) NO borrado, o si aparece en una factura o una nota de crédito posteadas (vender-a o facturar-a), en el libro de
/// clientes, en el libro contable o en el libro de inventario (los libros y los documentos posteados no tienen borrado lógico).
/// </summary>
public sealed class SocioNegocioUsoService(IDbSession session) : ISocioNegocioUsoService
{
    private const string Sql = """
        SELECT EXISTS (
            SELECT 1 FROM "FacturasVentaBorrador"
            WHERE "IsDeleted" = false AND ("SocioNegocioId" = @Id OR "SocioNegocioFacturarAId" = @Id)
        ) OR EXISTS (
            SELECT 1 FROM "FacturasVenta" WHERE "SocioNegocioId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "FacturasVenta" WHERE "SocioNegocioFacturarAId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "NotasCreditoVentaBorrador"
            WHERE "IsDeleted" = false AND ("SocioNegocioId" = @Id OR "SocioNegocioFacturarAId" = @Id)
        ) OR EXISTS (
            SELECT 1 FROM "NotasCreditoVenta" WHERE "SocioNegocioId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "NotasCreditoVenta" WHERE "SocioNegocioFacturarAId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "MovimientosCliente" WHERE "SocioNegocioId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "MovimientosContables" WHERE "SocioNegocioId" = @Id
        ) OR EXISTS (
            SELECT 1 FROM "MovimientosProducto" WHERE "SocioNegocioId" = @Id
        )
        """;

    public async Task<bool> EstaEnUsoAsync(Guid socioNegocioId, CancellationToken cancellationToken = default)
    {
        await session.EnsureOpenAsync(cancellationToken);
        return await session.Connection.ExecuteScalarAsync<bool>(
            new CommandDefinition(Sql, new { Id = socioNegocioId }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }

    public async Task BloquearAsync(Guid socioNegocioId, CancellationToken cancellationToken = default)
    {
        if (!session.HayTransaccionActiva)
        {
            throw new InvalidOperationException("Bloquear un socio de negocio requiere una transacción activa.");
        }

        await session.EnsureOpenAsync(cancellationToken);
        await session.Connection.ExecuteAsync(new CommandDefinition(
            """SELECT 1 FROM "SociosNegocio" WHERE "Id" = @Id FOR UPDATE""",
            new { Id = socioNegocioId }, session.CurrentTransaction, cancellationToken: cancellationToken));
    }
}
