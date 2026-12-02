/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.Productos.Commands;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Inventario;

namespace OpenSource1.Application.Features.Productos.Handlers;

/// <summary>
/// Borrado lógico de un producto. Mismo patrón de guarda que <c>DeleteAlmacenCommandHandler</c>: en una transacción y con
/// el bloqueo del producto del libro (<see cref="IRegistroMovimientosInventario.BloquearProductosAsync"/>) tomado ANTES de
/// comprobar si tiene movimientos (Task 4.3, pendiente de la Fase 3), para que un registro concurrente no deje movimientos
/// de un producto borrado.
/// </summary>
public sealed class DeleteProductoCommandHandler(IUnitOfWork unitOfWork, IRegistroMovimientosInventario registroMovimientos)
    : IRequestHandler<DeleteProductoCommand, Result>
{
    public async Task<Result> Handle(DeleteProductoCommand request, CancellationToken cancellationToken)
    {
        await using var transaccion = await unitOfWork.BeginTransactionAsync(cancellationToken);
        await registroMovimientos.BloquearProductosAsync([request.Id], cancellationToken);

        var repo = unitOfWork.Repository<Producto>();
        var entity = await repo.GetByIdAsync(new object[] { request.Id }, cancellationToken);
        if (entity is null)
        {
            return Result.Fallo(new Error(
                "producto.no_encontrado", "No se encontró el producto solicitado.", "Id"));
        }

        // El libro de inventario (append-only, sin FK-cascade de borrado) impide que un producto con movimientos
        // desaparezca aunque el borrado sea lógico: mismo motivo y mismo mensaje que DeleteAlmacenCommandHandler.
        var tieneMovimientos = await unitOfWork.Repository<MovimientoProducto>()
            .FirstOrDefaultAsync(x => x.ProductoId == entity.Id, cancellationToken: cancellationToken);
        if (tieneMovimientos is not null)
        {
            return Result.Fallo(new Error(
                "producto.conflicto",
                "No se puede eliminar el producto porque tiene movimientos de inventario registrados.",
                "Id"));
        }

        repo.Remove(entity);
        await unitOfWork.CommitAsync(cancellationToken);
        return Result.Exito();
    }
}
