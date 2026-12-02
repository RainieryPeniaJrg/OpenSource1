/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using OpenSource1.Application.Data;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>Inbox and durable business notification commit together, before transport ACK.</summary>
public sealed class VentaEventProcessor(IDbSession session, InboxStore inbox, NotificacionVentaStore notifications) : IVentaEventProcessor
{
    public async Task<ProcessingOutcome> ProcessAsync(VentaRealizadaV1 message, CancellationToken ct)
    {
        Validate(message);
        if (session.HayTransaccionActiva) throw new InvalidOperationException("processor_owns_transaction");
        var normalized = message with { Total = decimal.Parse(message.Total.ToString("G29", CultureInfo.InvariantCulture), CultureInfo.InvariantCulture) };
        var hash = Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(normalized, OutboxStore.Json)));
        await using var transaction = await session.BeginTransactionAsync(ct);
        if (!await inbox.RegisterAsync(message.EventId, hash, ct))
            return ProcessingOutcome.Duplicate;
        await notifications.InsertAsync(message, ct);
        await session.CommitAsync(ct);
        return ProcessingOutcome.Processed;
    }

    public static void Validate(VentaRealizadaV1? message)
    {
        if (message is null || message.SchemaVersion != 1 || message.EventType != "VentaRealizada"
            || message.EventId == Guid.Empty || message.VentaId == Guid.Empty
            || message.ClienteId == Guid.Empty || message.ClienteFacturarAId == Guid.Empty
            || message.Moneda != "DOP" || message.Total < 0 || message.Fecha == default
            || message.Fecha.Offset != TimeSpan.Zero || message.FechaRegistro == default
            || string.IsNullOrWhiteSpace(message.FacturaId) || message.FacturaId.Length > 20
            || string.IsNullOrWhiteSpace(message.CorrelationId) || message.CorrelationId.Length > 128)
            throw new VentaEventInvalidException("event_contract_invalid");
    }
}
