/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Api.Infrastructure;
using OpenSource1.Application.Features.Busqueda.Dtos;
using OpenSource1.Application.Features.Busqueda.Queries;
using OpenSource1.Application.Security;

namespace OpenSource1.Api.Controllers;

/// <summary>
/// Búsqueda global (Fix-Features A3): clientes, productos, facturas posteadas, borradores de factura, notas de crédito y sus
/// borradores. Hasta <c>limite</c> (1–20, por defecto 5) resultados por tipo; <c>q</c> recortado de 2 a 100 caracteres.
/// </summary>
[ApiController]
[Route("api/busqueda")]
public sealed class BusquedaController(ISender sender) : ControllerBase
{
    [HttpGet]
    [Authorize(Policy = ApplicationPolicies.CanConsult)]
    [ProducesResponseType<BusquedaGlobalResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Buscar(
        [FromQuery] string? q,
        [FromQuery] int limite = BuscarGlobalQuery.LimitePorDefecto,
        CancellationToken cancellationToken = default)
    {
        var result = await sender.Send(new BuscarGlobalQuery(q, limite), cancellationToken);
        return result.EsFallo ? result.ToActionResult() : Ok(result.Valor);
    }
}
