/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.Contabilidad.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Contabilidad;

/// <summary>Consultas del libro contable: listados paginados (Task 5.5, filtros ampliados en la 7.4) y balance de comprobación (7.4).</summary>
public interface IContabilidadReadRepository
{
    Task<Result<PagedResult<MovimientoContableResponse>>> ListMovimientosAsync(
        MovimientoContableSearchCriteria search, PageRequest paginacion, CancellationToken cancellationToken = default);

    Task<Result<PagedResult<RegistroContableResponse>>> ListRegistrosAsync(
        PageRequest paginacion, CancellationToken cancellationToken = default);

    /// <summary>
    /// Balance de comprobación del rango: cuentas de Posteo con movimientos en el rango o saldo inicial distinto de cero y
    /// cuentas de Encabezado como títulos, ordenadas por número; totales de las de Posteo.
    /// </summary>
    Task<BalanceComprobacionResponse> GetBalanceComprobacionAsync(
        BalanceComprobacionCriterios criterios, CancellationToken cancellationToken = default);
}
