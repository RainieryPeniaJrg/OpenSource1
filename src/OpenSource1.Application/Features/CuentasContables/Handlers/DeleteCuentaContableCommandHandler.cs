/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.CuentasContables.Commands;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Contabilidad;

namespace OpenSource1.Application.Features.CuentasContables.Handlers;

/// <summary>
/// Borrado lógico de una cuenta contable. Rechaza el borrado con 409 <c>cuenta_contable.conflicto</c> si la cuenta
/// está en uso (<see cref="ICuentaContableUsoService"/>: movimientos contables, setups o grupos de cliente —
/// guarda preparada en la 5.2 y ampliada por las Tasks 5.3-5.5; desde la 5.3 cubre los grupos de cliente).
/// </summary>
public sealed class DeleteCuentaContableCommandHandler(IUnitOfWork unitOfWork, ICuentaContableUsoService usoService)
    : IRequestHandler<DeleteCuentaContableCommand, Result>
{
    public async Task<Result> Handle(DeleteCuentaContableCommand request, CancellationToken cancellationToken)
    {
        // En una transacción y con la fila de la cuenta bloqueada (FOR UPDATE) ANTES de evaluar el uso: un
        // IRegistroContable concurrente (que lee la cuenta FOR SHARE) no puede dejar movimientos de una cuenta borrada.
        await using var transaccion = await unitOfWork.BeginTransactionAsync(cancellationToken);
        await usoService.BloquearAsync(request.Id, cancellationToken);

        var repository = unitOfWork.Repository<CuentaContable>();
        var entity = await repository.GetByIdAsync([request.Id], cancellationToken);

        if (entity is null)
        {
            return Result.Fallo(new Error(
                "cuenta_contable.no_encontrado", "No se encontró la cuenta contable solicitada.", "Id"));
        }

        if (await usoService.EstaEnUsoAsync(request.Id, cancellationToken))
        {
            return Result.Fallo(new Error(
                "cuenta_contable.conflicto",
                "No se puede eliminar la cuenta contable porque está en uso.",
                "Id"));
        }

        repository.Remove(entity);
        await unitOfWork.CommitAsync(cancellationToken);

        return Result.Exito();
    }
}
