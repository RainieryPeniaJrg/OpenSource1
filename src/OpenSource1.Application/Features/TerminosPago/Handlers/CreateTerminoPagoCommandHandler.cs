/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.TerminosPago.Commands;
using OpenSource1.Application.Features.TerminosPago.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;

namespace OpenSource1.Application.Features.TerminosPago.Handlers;

public sealed class CreateTerminoPagoCommandHandler(IUnitOfWork unitOfWork)
    : IRequestHandler<CreateTerminoPagoCommand, Result<TerminoPagoResponse>>
{
    public async Task<Result<TerminoPagoResponse>> Handle(CreateTerminoPagoCommand request, CancellationToken cancellationToken)
    {
        var errores = TerminoPagoValidator.Validar(
            request.Codigo, request.Descripcion, request.DiasVencimiento, request.DiasDescuento, request.PorcentajeDescuento);

        if (errores.Count > 0)
        {
            return Result<TerminoPagoResponse>.Fallo([.. errores]);
        }

        var entity = new TerminoPago
        {
            Codigo = request.Codigo.Trim(),
            Descripcion = request.Descripcion.Trim(),
            DiasVencimiento = request.DiasVencimiento,
            DiasDescuento = request.DiasDescuento,
            PorcentajeDescuento = request.PorcentajeDescuento
        };

        await unitOfWork.Repository<TerminoPago>().AddAsync(entity, cancellationToken);
        await unitOfWork.SaveChangesAsync(cancellationToken);

        return Result<TerminoPagoResponse>.Exito(ToResponse(entity));
    }

    public static TerminoPagoResponse ToResponse(TerminoPago x) => new()
    {
        Id = x.Id,
        Codigo = x.Codigo,
        Descripcion = x.Descripcion,
        DiasVencimiento = x.DiasVencimiento,
        DiasDescuento = x.DiasDescuento,
        PorcentajeDescuento = x.PorcentajeDescuento,
        CreatedAtUtc = x.CreatedAtUtc.UtcDateTime,
        UpdatedAtUtc = x.UpdatedAtUtc?.UtcDateTime,
        CreatedBy = x.CreatedBy,
        UpdatedBy = x.UpdatedBy
    };
}
