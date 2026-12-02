/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.MovimientosCliente.Dtos;

/// <summary>
/// Movimiento del libro de clientes con su importe restante DERIVADO (<c>Σ detalle.Importe</c>) y la marca de abierto
/// (<c>restante ≠ 0</c>). Append-only: sin <c>Xmin</c> ni campos de modificación.
/// </summary>
public sealed class MovimientoClienteResponse
{
    public long Id { get; init; }
    public Guid SocioNegocioId { get; init; }
    public DateOnly FechaRegistro { get; init; }
    public DateOnly FechaDocumento { get; init; }
    public DateOnly FechaVencimiento { get; init; }
    public TipoDocumentoCliente TipoDocumento { get; init; }
    public string NumeroDocumento { get; init; } = string.Empty;
    public string? Descripcion { get; init; }
    public decimal ImporteOriginal { get; init; }
    public decimal ImporteRestante { get; init; }
    public bool Abierta { get; init; }
    public Guid GrupoClienteContableId { get; init; }
    public Guid CuentaCxCId { get; init; }

    /// <summary>Número ACTUAL de la cuenta de CxC congelada.</summary>
    public string? NumeroCuentaCxC { get; init; }

    public TipoOrigenMovimiento TipoOrigen { get; init; }
    public string ClaveOrigen { get; init; } = string.Empty;
    public DateTime CreatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
}
