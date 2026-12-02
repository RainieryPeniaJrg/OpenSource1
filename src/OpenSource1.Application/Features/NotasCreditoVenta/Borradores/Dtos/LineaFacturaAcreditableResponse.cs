/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.NotasCreditoVenta.Borradores.Dtos;

/// <summary>
/// Línea de la factura de un borrador que se puede acreditar (Producto o CuentaContable), con lo facturado, lo ya acreditado por
/// notas POSTEADAS (sin la propia nota de un borrador Posteada), lo pendiente y, si el borrador ya la incluye, el Id y la cantidad de
/// su línea de nota.
/// </summary>
public sealed class LineaFacturaAcreditableResponse
{
    public long LineaFacturaVentaId { get; init; }
    public int NumeroLinea { get; init; }
    public TipoLineaFactura Tipo { get; init; }
    public Guid? ProductoId { get; init; }
    public string? ProductoCodigo { get; init; }
    public Guid? CuentaContableId { get; init; }
    public string? CuentaContableNumero { get; init; }
    public string? Descripcion { get; init; }
    public string? UnidadMedidaCodigo { get; init; }
    public decimal PrecioUnitario { get; init; }
    public decimal PorcentajeDescuentoLinea { get; init; }
    public decimal CantidadFacturada { get; init; }
    public decimal CantidadAcreditada { get; init; }
    public decimal CantidadPendiente { get; init; }
    public Guid? LineaNotaId { get; init; }
    public decimal? CantidadEnBorrador { get; init; }
}
