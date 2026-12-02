/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.DiariosInventario.Registros.Dtos;

/// <summary>DTO de lectura de un registro de diario (append-only: sin <c>Xmin</c> ni campos de modificación).</summary>
public sealed class RegistroDiarioResponse
{
    public long Id { get; init; }
    public string NumeroRegistro { get; init; } = string.Empty;
    public Guid LoteDiarioId { get; init; }

    /// <summary>Código del lote (aunque esté borrado lógicamente: el registro sigue siendo historia).</summary>
    public string? LoteDiarioCodigo { get; init; }

    public long DesdeMovimientoProducto { get; init; }
    public long HastaMovimientoProducto { get; init; }
    public int Lineas { get; init; }
    public DateTime FechaCreacion { get; init; }
    public string CreadoPor { get; init; } = string.Empty;
}
