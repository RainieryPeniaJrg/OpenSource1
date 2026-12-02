/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.CategoriasProducto.Commands;
using OpenSource1.Application.Features.CategoriasProducto.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;

namespace OpenSource1.Application.Features.CategoriasProducto.Handlers;

public sealed class UpdateCategoriaProductoCommandHandler(IUnitOfWork unitOfWork)
    : IRequestHandler<UpdateCategoriaProductoCommand, Result<CategoriaProductoResponse>>
{
    public async Task<Result<CategoriaProductoResponse>> Handle(UpdateCategoriaProductoCommand request, CancellationToken cancellationToken)
    {
        var errores = CategoriaProductoValidator.Validar(request.Codigo, request.Nombre);

        if (errores.Count > 0)
        {
            return Result<CategoriaProductoResponse>.Fallo([.. errores]);
        }

        var repository = unitOfWork.Repository<CategoriaProducto>();
        var entity = await repository.GetByIdAsync([request.Id], cancellationToken);

        if (entity is null)
        {
            return Result<CategoriaProductoResponse>.Fallo(new Error(
                "categoria_producto.no_encontrado", "No se encontró la categoría solicitada.", "Id"));
        }

        var (error, padre) = await CategoriaProductoJerarquia.ValidarPadreAsync(
            repository, request.Id, request.CategoriaPadreId, cancellationToken);

        if (error is not null)
        {
            return Result<CategoriaProductoResponse>.Fallo(error.Value);
        }

        entity.Codigo = CategoriaProductoValidator.NormalizarCodigo(request.Codigo);
        entity.Nombre = request.Nombre.Trim();
        entity.CategoriaPadreId = request.CategoriaPadreId;

        repository.Update(entity);
        await unitOfWork.SaveChangesAsync(cancellationToken);

        return Result<CategoriaProductoResponse>.Exito(CreateCategoriaProductoCommandHandler.ToResponse(entity, padre));
    }
}
