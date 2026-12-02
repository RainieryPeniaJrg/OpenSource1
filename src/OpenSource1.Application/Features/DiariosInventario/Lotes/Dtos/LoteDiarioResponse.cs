/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.DiariosInventario.Lotes.Dtos;

/// <summary>
/// DTO de lectura de un lote de diario. <see cref="NumeroLineas"/> es un conteo derivado (para la UI, que
/// muestra cuántas líneas tiene el lote sin tener que pedirlas). <see cref="Xmin"/> es el token de
/// concurrencia optimista (Postgres <c>xmin</c>) que el cliente debe reenviar en el PUT.
/// </summary>
public sealed class LoteDiarioResponse
{
    public Guid Id { get; init; }
    public Guid PlantillaDiarioId { get; init; }
    public string Codigo { get; init; } = string.Empty;
    public string Nombre { get; init; } = string.Empty;
    public Guid? SerieId { get; init; }
    public bool Bloqueado { get; init; }
    public int NumeroLineas { get; init; }
    public long Xmin { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public string? UpdatedBy { get; init; }
}
