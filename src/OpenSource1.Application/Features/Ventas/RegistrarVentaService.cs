/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data.Common;
using System.Text.Json;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.FacturasVenta.Posteo;
using OpenSource1.Application.Integration;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Ventas;

public sealed class RegistrarVentaService(IUnitOfWork unit, IVentaIdempotencyStore idempotency,
    BorradorVentaNucleo drafts, PosteoFacturaVentaNucleo posting)
{
    private const string Operation = "ventas.create.v1";
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    public async Task<Result<VentaCreada>> EjecutarAsync(VentaSolicitud solicitud, string actorId, string idempotencyKey,
        string correlationId, CancellationToken ct)
    {
        var result = await EjecutarConRespuestaAsync(solicitud, actorId, idempotencyKey, correlationId, ct);
        return result.EsFallo ? Result<VentaCreada>.Fallo(result) : Result<VentaCreada>.Exito(result.Valor.Venta);
    }

    public async Task<Result<VentaRespuesta>> EjecutarConRespuestaAsync(VentaSolicitud solicitud, string actorId,
        string idempotencyKey, string correlationId, CancellationToken ct)
    {
        var errors = VentaSolicitudValidator.Validate(solicitud, actorId, idempotencyKey);
        if (errors.Count > 0) return Result<VentaRespuesta>.Fallo([.. errors]);
        if (unit.HayTransaccionActiva) throw new InvalidOperationException("RegistrarVenta owns its transaction.");
        var normalized = solicitud with
        {
            ClienteFacturarAId = solicitud.ClienteFacturarAId ?? solicitud.ClienteId,
            Descripcion = string.IsNullOrWhiteSpace(solicitud.Descripcion) ? null : solicitud.Descripcion.Trim(),
            Lineas = solicitud.Lineas.Select(p => p with { DescuentoPorcentaje = p.DescuentoPorcentaje ?? 0 }).ToArray()
        };
        var hash = VentaRequestHash.Compute(normalized);
        try
        {
            await using var transaction = await unit.BeginTransactionAsync(ct);
            var reserved = await idempotency.ReserveAsync(actorId, Operation, idempotencyKey, hash, ct);
            if (reserved.Conflict) return Result<VentaRespuesta>.Fallo(new Error("venta.idempotencia.conflicto", "La clave ya se usó con otro contenido.", "Idempotency-Key"));
            if (reserved.StatusCode is { } status)
            {
                var sale = JsonSerializer.Deserialize<VentaCreada>(reserved.Body!, Json)
                    ?? throw new InvalidOperationException("idempotency_reply_invalid");
                return Result<VentaRespuesta>.Exito(new(status, reserved.Body!, reserved.Location!, sale));
            }
            var draft = await drafts.CrearAsync(normalized, ct);
            if (draft.EsFallo) return Result<VentaRespuesta>.Fallo(draft);
            var posted = await posting.EjecutarAsync(draft.Valor, correlationId, ct);
            if (posted.EsFallo) return Result<VentaRespuesta>.Fallo(posted);
            var value = posted.Valor;
            var created = new VentaCreada(value.VentaId, value.Resultado.Numero, value.ClienteId, value.ClienteFacturarAId,
                value.FechaRegistro, value.Resultado.ImporteTotal, value.Moneda, value.EventoId, value.Resultado.RegistroContable);
            var body = JsonSerializer.Serialize(created, Json);
            var location = "/api/facturas/" + Uri.EscapeDataString(created.FacturaId);
            await idempotency.CompleteAsync(actorId, Operation, idempotencyKey, created.VentaId, 201, body, location, ct);
            await unit.CommitAsync(ct);
            return Result<VentaRespuesta>.Exito(new(201, body, location, created));
        }
        catch (DbException error) when (error.SqlState is "40001" or "40P01" or "23505")
        {
            return Result<VentaRespuesta>.Fallo(new Error("venta.concurrente.conflicto", "La operación encontró un conflicto concurrente. Reintente con la misma clave."));
        }
    }
}
