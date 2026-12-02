/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.Inventario.Consultas.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Inventario.Consultas;

/// <summary>
/// Vistas de solo lectura del libro de inventario (Task 7.2), paginadas y con orden por allow-list. Todo se DERIVA de
/// <c>MovimientosProducto</c>/<c>MovimientosValor</c> (D1): nada se almacena. Los criterios llegan ya validados por los handlers.
/// </summary>
public interface IInventarioConsultasReadRepository
{
    Task<PagedResult<MovimientoProductoVistaResponse>> ListMovimientosProductoAsync(
        MovimientoProductoVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default);

    Task<PagedResult<MovimientoValorVistaResponse>> ListMovimientosValorAsync(
        MovimientoValorVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default);

    /// <summary><paramref name="criterios"/> debe traer la fecha de corte ya resuelta.</summary>
    Task<ExistenciasVistaResponse> ListExistenciasAsync(
        ExistenciaVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default);
}
