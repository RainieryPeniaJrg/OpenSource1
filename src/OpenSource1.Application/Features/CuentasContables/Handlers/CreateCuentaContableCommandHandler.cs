/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.CuentasContables.Commands;
using OpenSource1.Application.Features.CuentasContables.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Contabilidad;

namespace OpenSource1.Application.Features.CuentasContables.Handlers;

public sealed class CreateCuentaContableCommandHandler(IUnitOfWork unitOfWork)
    : IRequestHandler<CreateCuentaContableCommand, Result<CuentaContableResponse>>
{
    public async Task<Result<CuentaContableResponse>> Handle(CreateCuentaContableCommand request, CancellationToken cancellationToken)
    {
        var errores = CuentaContableValidator.Validar(
            request.Numero, request.Nombre, request.TipoCuenta, request.TipoResultado, request.Sangria);

        if (errores.Count > 0)
        {
            return Result<CuentaContableResponse>.Fallo([.. errores]);
        }

        var entity = new CuentaContable
        {
            Numero = CuentaContableValidator.NormalizarNumero(request.Numero),
            Nombre = request.Nombre.Trim(),
            TipoCuenta = request.TipoCuenta,
            TipoResultado = request.TipoResultado,
            PosteoDirecto = request.PosteoDirecto,
            Bloqueada = request.Bloqueada,
            Sangria = request.Sangria
        };

        var repository = unitOfWork.Repository<CuentaContable>();
        await repository.AddAsync(entity, cancellationToken);
        await unitOfWork.SaveChangesAsync(cancellationToken);

        return Result<CuentaContableResponse>.Exito(ToResponse(entity, repository.ObtenerVersionActual(entity)));
    }

    public static CuentaContableResponse ToResponse(CuentaContable x, long xmin) => new()
    {
        Id = x.Id,
        Numero = x.Numero,
        Nombre = x.Nombre,
        TipoCuenta = x.TipoCuenta,
        TipoResultado = x.TipoResultado,
        PosteoDirecto = x.PosteoDirecto,
        Bloqueada = x.Bloqueada,
        Sangria = x.Sangria,
        Xmin = xmin,
        CreatedAtUtc = x.CreatedAtUtc.UtcDateTime,
        UpdatedAtUtc = x.UpdatedAtUtc?.UtcDateTime,
        CreatedBy = x.CreatedBy,
        UpdatedBy = x.UpdatedBy
    };
}
