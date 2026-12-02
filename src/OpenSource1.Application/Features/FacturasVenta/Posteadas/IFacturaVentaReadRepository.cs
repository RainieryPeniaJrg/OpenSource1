/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.FacturasVenta.Posteadas.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FacturasVenta.Posteadas;

/// <summary>Consultas de las facturas de venta posteadas (Task 6.3). Las escribe solo el motor de posteo (Task 6.4).</summary>
public interface IFacturaVentaReadRepository
{
    /// <summary>Cabecera, líneas (por <c>NumeroLinea</c>) y líneas de IVA (por identificador), o <c>null</c> si no existe.</summary>
    Task<FacturaVentaDetalleResponse?> GetByNumeroAsync(string numero, CancellationToken cancellationToken = default);

    Task<PagedResult<FacturaVentaResponse>> ListAsync(
        FacturaVentaSearchCriteria search, PageRequest paginacion, CancellationToken cancellationToken = default);
}
