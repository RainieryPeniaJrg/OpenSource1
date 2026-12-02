/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities.Inventario;

/// <summary>
/// Lote de un diario de inventario (Fase 4): agrupa las <see cref="LineaDiario"/> que se registran juntas
/// (Task 4.3). Es un maestro con soft delete y concurrencia optimista (<c>xmin</c>), no un documento
/// posteado.
/// </summary>
public sealed class LoteDiario : BaseEntity
{
    public Guid PlantillaDiarioId { get; set; }

    /// <summary>Mayúsculas; único junto con <see cref="PlantillaDiarioId"/> (índice parcial, filas vivas).</summary>
    public required string Codigo { get; set; }

    public required string Nombre { get; set; }

    /// <summary>Serie a usar al registrar (Task 4.3); <see langword="null"/> = la de la plantilla.</summary>
    public Guid? SerieId { get; set; }

    /// <summary>Un lote bloqueado no admite altas/modificaciones/borrados de línea ni registro.</summary>
    public bool Bloqueado { get; set; }
}
