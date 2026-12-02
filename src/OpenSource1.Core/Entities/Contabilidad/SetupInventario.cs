/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities.Contabilidad;

/// <summary>
/// Intersección almacén × grupo de inventario (spec 5.3, <c>SetupsInventario</c>): cuenta de activo del inventario, de ajuste
/// y de variación de costo. <see cref="GrupoInventarioId"/> es el eje principal (obligatorio); <see cref="AlmacenId"/>
/// <see langword="null"/> es el comodín ("cualquier almacén").
/// </summary>
public sealed class SetupInventario : BaseEntity
{
    public Guid? AlmacenId { get; set; }

    public Guid GrupoInventarioId { get; set; }

    public Guid CuentaInventarioId { get; set; }

    public Guid CuentaAjusteInventarioId { get; set; }

    public Guid CuentaVariacionCostoId { get; set; }
}
