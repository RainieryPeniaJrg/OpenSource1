/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.NotasCreditoVenta.Borradores.Dtos;

/// <summary>
/// Línea de un borrador de nota de crédito con los valores copiados de la factura, los códigos resueltos por JOIN y, de la línea de
/// la factura, lo facturado y lo ya acreditado por notas posteadas (sin la propia nota de un borrador Posteada).
/// </summary>
public sealed class LineaNotaCreditoVentaBorradorResponse
{
    public Guid Id { get; init; }
    public Guid NotaCreditoVentaBorradorId { get; init; }
    public long LineaFacturaVentaId { get; init; }
    public int NumeroLinea { get; init; }
    public TipoLineaFactura Tipo { get; init; }
    public Guid? ProductoId { get; init; }
    public string? ProductoCodigo { get; init; }
    public Guid? CuentaContableId { get; init; }
    public string? CuentaContableNumero { get; init; }
    public string? Descripcion { get; init; }
    public Guid? AlmacenId { get; init; }
    public string? AlmacenCodigo { get; init; }
    public Guid? UnidadMedidaId { get; init; }
    public string? UnidadMedidaCodigo { get; init; }
    public decimal CantidadPorUnidadMedida { get; init; }
    public decimal Cantidad { get; init; }
    public decimal CantidadFacturada { get; init; }
    public decimal CantidadAcreditada { get; init; }
    public decimal PrecioUnitario { get; init; }
    public decimal PorcentajeDescuentoLinea { get; init; }
    public decimal ImporteDescuentoLinea { get; init; }
    public decimal ImporteLinea { get; init; }
    public Guid? GrupoProductoId { get; init; }
    public Guid? GrupoIvaProductoId { get; init; }
    public Guid? GrupoInventarioId { get; init; }
    public string? IdentificadorIva { get; init; }
    public decimal PorcentajeIva { get; init; }
    public bool DevolverInventario { get; init; }
    public long Xmin { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public string? UpdatedBy { get; init; }
}
