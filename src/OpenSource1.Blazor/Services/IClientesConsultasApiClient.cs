/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.MovimientosCliente;
using OpenSource1.Application.Features.MovimientosCliente.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Blazor.Services;

/// <summary>
/// Cliente tipado de las vistas de clientes (Task 7.3): <c>GET api/clientes/{id}/movimientos</c> con todos sus filtros y
/// <c>GET api/clientes/estado-cuenta</c>. Un 400 devuelve los mensajes reales de la API en
/// <see cref="ConsultaResultado{T}.Errors"/>; un 404 del socio de la ruta, "No se encontró el cliente indicado."
/// </summary>
public interface IClientesConsultasApiClient
{
    Task<ConsultaResultado<PagedResult<MovimientoClienteResponse>>> ListMovimientosAsync(
        MovimientoClienteSearchCriteria criterios, PageRequest paginacion, CancellationToken cancellationToken = default);

    Task<ConsultaResultado<EstadoCuentaResponse>> GetEstadoCuentaAsync(
        EstadoCuentaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default);
}
