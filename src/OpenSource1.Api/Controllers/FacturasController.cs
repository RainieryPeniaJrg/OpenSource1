/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Api.Infrastructure;
using OpenSource1.Application.Features.FacturasVenta.Posteadas.Dtos;
using OpenSource1.Application.Features.FacturasVenta.Posteadas.Queries;
using OpenSource1.Application.Security;

namespace OpenSource1.Api.Controllers;

[ApiController]
[Route("api/facturas")]
public sealed class FacturasController(ISender sender) : ControllerBase
{
    /// <summary>Read an immutable posted invoice by legal number (string, at most 20 characters), not draft GUID.</summary>
    [HttpGet("{id:maxlength(20)}")]
    [Authorize(Policy = ApplicationPolicies.CanConsult)]
    [ProducesResponseType<FacturaVentaDetalleResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        var result = await sender.Send(new GetFacturaVentaByNumeroQuery(id), ct);
        return result.EsFallo ? result.ToActionResult() : Ok(result.Valor);
    }
}
