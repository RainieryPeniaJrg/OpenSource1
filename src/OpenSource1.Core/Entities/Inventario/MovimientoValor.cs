/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Core.Entities.Inventario;

/// <summary>
/// Fila del libro de valor (append-only, mismo trigger que <see cref="MovimientoProducto"/> pero sin
/// excepción para UPDATE: aquí ni siquiera la cantidad restante cambia). No hereda de
/// <see cref="BaseEntity"/> por la misma razón que <see cref="MovimientoProducto"/>.
/// </summary>
/// <remarks>
/// Deliberadamente NO implementa <c>IAggregateRoot</c> (revisión final de la Fase 3): así
/// <c>IUnitOfWork.Repository&lt;T&gt;()</c>/<c>GenericRepository</c> no compilan con esta entidad y nadie puede volver
/// a escribirla por ahí (Update/Remove del change tracker), que es justo lo que el libro append-only prohíbe. Nada en
/// el código la usa con <c>Repository&lt;MovimientoValor&gt;()</c>; EF la sigue mapeando igual, porque el mapeo de
/// <c>ApplicationDbContext</c> no depende de esa interfaz.
/// </remarks>
public sealed class MovimientoValor
{
    public long Id { get; set; }

    /// <summary>FK opcional a <see cref="MovimientoProducto"/>: nulo en ajustes de redondeo sin cantidad asociada.</summary>
    public long? MovimientoProductoId { get; set; }

    public Guid ProductoId { get; set; }
    public Guid AlmacenId { get; set; }
    public TipoValor TipoValor { get; set; }
    public TipoMovimientoInventario TipoMovimiento { get; set; }
    public DateOnly FechaRegistro { get; set; }

    /// <summary>numeric(18,6); 0 en ajustes/redondeo.</summary>
    public decimal CantidadValorada { get; set; }

    /// <summary>numeric(18,6).</summary>
    public decimal CantidadFacturada { get; set; }

    /// <summary>numeric(18,4) con signo.</summary>
    public decimal ImporteCosto { get; set; }

    /// <summary>numeric(18,4).</summary>
    public decimal CostoPorUnidad { get; set; }

    /// <summary>numeric(18,4).</summary>
    public decimal ImporteVenta { get; set; }

    /// <summary>numeric(18,4); 0 hasta que el posteo a contabilidad lo iguale a <see cref="ImporteCosto"/>.</summary>
    public decimal ImporteCostoPosteadoContabilidad { get; set; }

    public bool Ajuste { get; set; }
    public TipoDocumentoInventario TipoDocumento { get; set; }

    /// <summary>varchar(20).</summary>
    public string? NumeroDocumento { get; set; }

    public int NumeroLineaDocumento { get; set; }

    /// <summary>
    /// Grupos CONGELADOS al registrar (Task 5.5, D8), FK a <c>GruposInventario</c>/<c>GruposNegocio</c>/<c>GruposProducto</c>:
    /// inventario y producto del producto, negocio del socio. Null si el producto no tenía grupo: el batch de costo (Task 5.6)
    /// lo trata como grupo faltante. <see cref="GrupoNegocioId"/> es null sin socio y TAMBIÉN con un socio sin grupo (en
    /// runtime se congela tal cual: comodín del setup general); en cambio, el backfill de la migración <c>AddLibroContable</c>
    /// puso NACIONAL a los movimientos existentes de socios sin grupo (y null a los que no tenían socio).
    /// </summary>
    public Guid? GrupoInventarioId { get; set; }
    public Guid? GrupoNegocioId { get; set; }
    public Guid? GrupoProductoId { get; set; }

    public TipoOrigenMovimiento TipoOrigen { get; set; }

    /// <summary>varchar(50).</summary>
    public required string ClaveOrigen { get; set; }

    public DateTimeOffset CreatedAtUtc { get; set; }

    /// <summary>varchar(100).</summary>
    public required string CreatedBy { get; set; }

    public Guid? UsuarioId { get; set; }
}
