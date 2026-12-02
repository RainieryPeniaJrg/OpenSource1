/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.MovimientosCliente.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.MovimientosCliente.Queries;

public sealed record ListMovimientosClienteQuery(MovimientoClienteSearchCriteria Search, PageRequest Paginacion)
    : IRequest<Result<PagedResult<MovimientoClienteResponse>>>;

public sealed record GetSaldoClienteQuery(Guid SocioNegocioId) : IRequest<Result<SaldoClienteResponse>>;

/// <summary>
/// Movimientos ABIERTOS del cliente (restante ≠ 0), sin paginar y en orden cronológico (<c>FechaRegistro</c>, <c>Id</c>): lo que
/// la pantalla de cobros necesita para elegir qué pago aplicar a qué factura (Task 6.5).
/// </summary>
public sealed record ListMovimientosAbiertosClienteQuery(Guid SocioNegocioId) : IRequest<Result<IReadOnlyList<MovimientoClienteResponse>>>;

/// <summary>
/// Estado de cuenta por antigüedad de saldos (Task 7.3): todos los clientes (paginado por cliente) o uno, a una fecha de corte.
/// </summary>
public sealed record GetEstadoCuentaQuery(EstadoCuentaCriterios Criterios, PageRequest Paginacion)
    : IRequest<Result<EstadoCuentaResponse>>;
