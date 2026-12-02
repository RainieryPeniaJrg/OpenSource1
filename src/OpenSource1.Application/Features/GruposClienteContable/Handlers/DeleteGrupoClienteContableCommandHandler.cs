/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.GruposClienteContable.Commands;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Contabilidad;

namespace OpenSource1.Application.Features.GruposClienteContable.Handlers;

/// <summary>
/// Borrado lógico. En uso por un socio de negocio vivo (<see cref="IGrupoContableUsoService"/>) → 409
/// <c>grupo_cliente_contable.conflicto</c>.
/// </summary>
public sealed class DeleteGrupoClienteContableCommandHandler(IUnitOfWork unitOfWork, IGrupoContableUsoService usoService)
    : IRequestHandler<DeleteGrupoClienteContableCommand, Result>
{
    public async Task<Result> Handle(DeleteGrupoClienteContableCommand request, CancellationToken cancellationToken)
    {
        var repository = unitOfWork.Repository<GrupoClienteContable>();
        var entity = await repository.FirstOrDefaultAsync(x => x.Id == request.Id, asTracking: true, cancellationToken: cancellationToken);
        if (entity is null)
        {
            return Result.Fallo(GrupoClienteContableReglas.NoEncontrado());
        }

        if (await usoService.GrupoClienteContableEnUsoAsync(request.Id, cancellationToken))
        {
            return Result.Fallo(new Error(
                "grupo_cliente_contable.conflicto",
                $"No se puede eliminar el grupo contable de cliente {entity.Codigo} porque está en uso.",
                "Id"));
        }

        repository.Remove(entity);
        await unitOfWork.SaveChangesAsync(cancellationToken);
        return Result.Exito();
    }
}
