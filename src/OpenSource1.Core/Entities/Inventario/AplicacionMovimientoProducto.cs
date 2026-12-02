/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities.Inventario;

/// <summary>
/// Aplicación FIFO de una salida contra una o más entradas (fracciones de <see cref="MovimientoProducto.Cantidad"/>
/// consumidas). Append-only, mismo trigger que el resto del libro. No hereda de <see cref="BaseEntity"/> por la
/// misma razón que <see cref="MovimientoProducto"/>.
/// </summary>
/// <remarks>
/// Deliberadamente NO implementa <c>IAggregateRoot</c> (revisión final de la Fase 3): mismo motivo que
/// <see cref="MovimientoValor"/>: sin ella, <c>IUnitOfWork.Repository&lt;T&gt;()</c>/<c>GenericRepository</c> no
/// compilan con esta entidad. Nada en el código la usa así; EF la sigue mapeando igual.
/// </remarks>
public sealed class AplicacionMovimientoProducto
{
    public long Id { get; set; }
    public long MovimientoEntradaId { get; set; }
    public long MovimientoSalidaId { get; set; }

    /// <summary>numeric(18,6), siempre mayor que cero.</summary>
    public decimal Cantidad { get; set; }

    public DateOnly FechaRegistro { get; set; }
}
