/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Ventas;

public sealed record VentaCreada(Guid VentaId, string FacturaId, Guid ClienteId, Guid ClienteFacturarAId,
    DateOnly FechaRegistro, decimal Total, string Moneda, Guid EventoId, string? RegistroContable);

/// <summary>The persisted wire reply avoids reserialization changes during idempotent replay.</summary>
public sealed record VentaRespuesta(int StatusCode, string Body, string Location, VentaCreada Venta);
