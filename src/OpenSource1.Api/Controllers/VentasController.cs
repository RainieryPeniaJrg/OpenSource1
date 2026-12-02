/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.ComponentModel.DataAnnotations;
using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Api.Infrastructure;
using OpenSource1.Application.Features.Ventas;
using OpenSource1.Application.Security;

namespace OpenSource1.Api.Controllers;

[ApiController]
[Route("api/ventas")]
public sealed class VentasController(RegistrarVentaService service) : ControllerBase
{
    /// <summary>Complete one sale atomically. Server prices; notification delivery remains asynchronous.</summary>
    [HttpPost]
    [Authorize(Policy = ApplicationPolicies.CanEmitirFactura)]
    // This command issues immediately; its temporary draft is private to the transaction.
    // Draft capture remains a separate permission on the existing draft endpoints.
    [RequestSizeLimit(1048576)]
    [ProducesResponseType<VentaCreada>(StatusCodes.Status201Created)]
    [ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status403Forbidden)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    [ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status409Conflict)]
    [ProducesResponseType(StatusCodes.Status413PayloadTooLarge)]
    public async Task<IActionResult> Create([FromBody] VentaSolicitud request,
        [FromHeader(Name = "Idempotency-Key"), Required, StringLength(128, MinimumLength = 1), RegularExpression("^[A-Za-z0-9._:-]+$")] string idempotencyKey,
        CancellationToken ct)
    {
        var actor = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (actor is null) return Unauthorized();
        var result = await service.EjecutarConRespuestaAsync(request, actor, idempotencyKey, HttpContext.TraceIdentifier, ct);
        if (result.EsFallo) return result.ToActionResult();
        Response.Headers.Location = result.Valor.Location;
        return new ContentResult { StatusCode = result.Valor.StatusCode, ContentType = "application/json", Content = result.Valor.Body };
    }
}
