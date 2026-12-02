/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.NotasCreditoVenta.Posteadas.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.NotasCreditoVenta.Posteadas;

/// <summary>
/// Filtros de <c>GET api/notas-credito-venta</c>: número, factura y nombre de facturación (texto con la sintaxis de
/// <c>FilterExpressionBuilder</c>), socio (vender-a o facturar-a) y rango de <c>FechaRegistro</c> (ambos incluidos).
/// </summary>
public sealed record NotaCreditoVentaSearchCriteria(
    string? Numero = null,
    string? FacturaVentaNumero = null,
    string? NombreFacturacion = null,
    Guid? SocioNegocioId = null,
    DateOnly? Desde = null,
    DateOnly? Hasta = null);

/// <summary>Consultas de las notas de crédito posteadas (las escribe solo el motor de posteo).</summary>
public interface INotaCreditoVentaReadRepository
{
    Task<NotaCreditoVentaDetalleResponse?> GetByNumeroAsync(string numero, CancellationToken cancellationToken = default);

    Task<PagedResult<NotaCreditoVentaResponse>> ListAsync(
        NotaCreditoVentaSearchCriteria search, PageRequest paginacion, CancellationToken cancellationToken = default);
}
