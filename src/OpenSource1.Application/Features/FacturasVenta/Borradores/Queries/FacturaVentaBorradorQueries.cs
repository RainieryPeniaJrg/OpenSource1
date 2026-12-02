/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.FacturasVenta.Borradores.Dtos;
using OpenSource1.Application.Features.FacturasVenta.Calculo;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FacturasVenta.Borradores.Queries;

public sealed record GetFacturaVentaBorradorByIdQuery(Guid Id) : IRequest<Result<FacturaVentaBorradorResponse>>;

public sealed record ListFacturasVentaBorradorQuery(FacturaVentaBorradorSearchCriteria Search, PageRequest Paginacion)
    : IRequest<Result<PagedResult<FacturaVentaBorradorResponse>>>;

/// <summary>Todas las líneas vivas del borrador, por <c>NumeroLinea</c>. Borrador inexistente -&gt; 404.</summary>
public sealed record ListLineasFacturaVentaBorradorQuery(Guid FacturaVentaBorradorId)
    : IRequest<Result<IReadOnlyList<LineaFacturaVentaBorradorResponse>>>;

public sealed record GetLineaFacturaVentaBorradorByIdQuery(Guid Id) : IRequest<Result<LineaFacturaVentaBorradorResponse>>;

/// <summary>Vista previa de los totales (derivados, D1) con <see cref="CalculadoraIvaFactura"/>. Borrador inexistente -&gt; 404.</summary>
public sealed record GetTotalesFacturaVentaBorradorQuery(Guid FacturaVentaBorradorId) : IRequest<Result<TotalesFactura>>;
