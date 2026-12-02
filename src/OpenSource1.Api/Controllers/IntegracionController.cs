/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Api.Infrastructure;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Queries;
using OpenSource1.Application.Security;
namespace OpenSource1.Api.Controllers;

[ApiController]
[Route("api/integracion/eventos")]
[Authorize(Roles = ApplicationRoles.Administrator + "," + ApplicationRoles.Supervisor)]
public sealed class IntegracionController(IIntegracionConsultas queries, IIntegracionReplay replay) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> Get([FromQuery] IntegracionFiltro filter, CancellationToken ct)
    {
        if (filter.Estado is not (null or "" or "pending" or "published" or "received" or "retry" or "dlq"))
            return BadRequest(new ProblemDetails { Title = "Estado de integración inválido.", Status = 400 });
        return Ok(await queries.ConsultarAsync(filter, ct));
    }
    public sealed record ReplayRequest(bool Confirmar);
    [HttpPost("{eventId:guid}/reintentar")]
    [Authorize(Roles = ApplicationRoles.Administrator)]
    public async Task<IActionResult> Retry(Guid eventId, [FromBody] ReplayRequest request, CancellationToken ct)
    {
        if (!request.Confirmar) return BadRequest(new ProblemDetails { Title = "Confirme el reintento.", Status = 400 });
        var actor = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (actor is null) return Unauthorized();
        var result = await replay.ReintentarAsync(eventId, actor, ct);
        return result.EsFallo ? result.ToActionResult() : Accepted(new { eventId, estado = "pending" });
    }
}
