/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Common;
using OpenSource1.Application.Features.Contabilidad.Dtos;
using OpenSource1.Application.Features.Contabilidad.Queries;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Contabilidad.Handlers;

public sealed class ListMovimientosContablesQueryHandler(IContabilidadReadRepository readRepository)
    : IRequestHandler<ListMovimientosContablesQuery, Result<PagedResult<MovimientoContableResponse>>>
{
    public Task<Result<PagedResult<MovimientoContableResponse>>> Handle(
        ListMovimientosContablesQuery request, CancellationToken cancellationToken)
    {
        // Review Focus 5 (Task 7.4): filtros inválidos → 400 con el campo (todos a la vez), nunca 500.
        var errores = new List<Error>();
        if (request.Search is { Desde: { } desde, Hasta: { } hasta } && desde > hasta)
        {
            errores.Add(ContabilidadErrores.RangoFechasInvalido());
        }

        if (request.Search.TipoDocumento is { } tipo
            && !(tipo is >= short.MinValue and <= short.MaxValue && Enum.IsDefined(typeof(TipoDocumentoContable), (short)tipo)))
        {
            errores.Add(new Error(
                "contabilidad.tipo_documento_invalido",
                $"El tipo de documento {tipo} no es válido (0 Ninguno, 1 Costo de inventario, 2 Factura de venta, 3 Cobro).",
                "TipoDocumento"));
        }

        return errores.Count > 0
            ? Task.FromResult(Result<PagedResult<MovimientoContableResponse>>.Fallo([.. errores]))
            : readRepository.ListMovimientosAsync(request.Search, request.Paginacion, cancellationToken);
    }
}
