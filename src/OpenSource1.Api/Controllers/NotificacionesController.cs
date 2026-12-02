/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Api.Security;
using OpenSource1.Application.Features.Notificaciones;

namespace OpenSource1.Api.Controllers;

[ApiController]
[Route("api/notificaciones")]
[Authorize(AuthenticationSchemes = JwtBearerDefaults.AuthenticationScheme)]
[ServiceFilter(typeof(NotificacionesAccessGate))]
[ProducesResponseType(typeof(ProblemDetails), 400)]
[ProducesResponseType(typeof(ProblemDetails), 401)]
[ProducesResponseType(typeof(ProblemDetails), 403)]
[ProducesResponseType(typeof(ProblemDetails), 503)]
public sealed class NotificacionesController(INotificacionesLecturas store) : ControllerBase
{
    private string Reader => (string)HttpContext.Items[NotificacionesAccessGate.ReaderKey]!;
    private BadRequestObjectResult Invalid() => BadRequest(new ProblemDetails { Status = 400, Title = "Los datos enviados no son válidos." });
    private async Task<bool> InvalidInput(CancellationToken ct, params string[] allowedKeys)
    {
        if (Request.Query.Any(q => !allowedKeys.Contains(q.Key, StringComparer.OrdinalIgnoreCase) || q.Value.Count != 1)) return true;
        if (HttpContext.Features.Get<IHttpRequestBodyDetectionFeature>()?.CanHaveBody == true || Request.ContentLength > 0)
        {
            var first = new byte[1];
            if (await Request.Body.ReadAsync(first, ct) != 0) return true;
        }
        return false;
    }
    [HttpGet]
    [ProducesResponseType(typeof(NotificacionesPagina), 200)]
    public async Task<IActionResult> Get(CancellationToken ct)
    {
        if (await InvalidInput(ct, "pagina", "tamanoPagina", "soloNoLeidas")) return Invalid();
        var page = 1; var size = 20; var unread = false;
        if (Request.Query.TryGetValue("pagina", out var p) && !int.TryParse(p, NumberStyles.Integer, CultureInfo.InvariantCulture, out page) ||
            Request.Query.TryGetValue("tamanoPagina", out var s) && !int.TryParse(s, NumberStyles.Integer, CultureInfo.InvariantCulture, out size) ||
            Request.Query.TryGetValue("soloNoLeidas", out var u) && !bool.TryParse(u, out unread) || page < 1 || size is < 1 or > 100)
            return Invalid();
        return Ok(await store.ConsultarAsync(Reader, new(page, size, unread), ct));
    }
    [HttpGet("resumen")]
    [ProducesResponseType(typeof(NotificacionesResumen), 200)]
    public async Task<IActionResult> Resumen(CancellationToken ct)
    {
        if (await InvalidInput(ct)) return Invalid();
        return Ok(await store.ResumenAsync(Reader, ct));
    }
    [HttpPost("{eventId}/leida")]
    [ProducesResponseType(204)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> Marcar(string eventId, CancellationToken ct)
    {
        if (await InvalidInput(ct) || !Guid.TryParse(eventId, out var id) || id == Guid.Empty) return Invalid();
        return await store.MarcarAsync(Reader, id, ct) == LecturaResultado.NoExiste ? NotFound() : NoContent();
    }
    [HttpPost("leidas")]
    [ProducesResponseType(204)]
    public async Task<IActionResult> MarcarTodas(CancellationToken ct)
    {
        if (await InvalidInput(ct)) return Invalid();
        await store.MarcarTodasAsync(Reader, ct);
        return NoContent();
    }
}