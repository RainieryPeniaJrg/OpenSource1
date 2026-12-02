/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.FacturasVenta.Borradores.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.FacturasVenta.Borradores.Commands;

/// <summary>
/// Alta de una línea en el borrador de la RUTA (inexistente -&gt; 404). Campos por tipo:
/// <list type="bullet">
/// <item>Producto: <c>ProductoId</c> y <c>Cantidad</c> obligatorios; <c>UnidadMedidaId</c> <see langword="null"/> = la unidad base;
/// <c>AlmacenId</c> <see langword="null"/> = el de la cabecera; <c>PrecioUnitario</c> <see langword="null"/> = <c>PrecioVenta</c> × factor;
/// <c>Descripcion</c> <see langword="null"/> = nombre del producto. <c>CuentaContableId</c>/<c>GrupoIvaProductoId</c> no aplican.</item>
/// <item>CuentaContable: <c>CuentaContableId</c>, <c>GrupoIvaProductoId</c>, <c>Cantidad</c> y <c>PrecioUnitario</c> obligatorios;
/// <c>Descripcion</c> <see langword="null"/> = nombre de la cuenta. <c>ProductoId</c>/<c>AlmacenId</c>/<c>UnidadMedidaId</c> no aplican.</item>
/// <item>Comentario: solo <c>Descripcion</c> (obligatoria); cantidades/precio/descuento nulos o 0.</item>
/// </list>
/// <c>PorcentajeDescuentoLinea</c> <see langword="null"/> = 0. <c>NumeroLinea</c> lo asigna el sistema.
/// </summary>
public sealed record CreateLineaFacturaVentaBorradorCommand(
    Guid FacturaVentaBorradorId,
    TipoLineaFactura Tipo,
    Guid? ProductoId,
    Guid? CuentaContableId,
    string? Descripcion,
    Guid? AlmacenId,
    Guid? UnidadMedidaId,
    decimal? Cantidad,
    decimal? PrecioUnitario,
    decimal? PorcentajeDescuentoLinea,
    Guid? GrupoIvaProductoId) : IRequest<Result<LineaFacturaVentaBorradorResponse>>;

/// <summary>
/// Modificación de una línea: reemplazo completo con los mismos valores por defecto que el alta (una línea es un borrador de
/// un solo paso). <c>FacturaVentaBorradorId</c> y <c>NumeroLinea</c> son inmutables. <c>Xmin</c> obligatorio.
/// </summary>
public sealed record UpdateLineaFacturaVentaBorradorCommand(
    Guid Id,
    TipoLineaFactura Tipo,
    Guid? ProductoId,
    Guid? CuentaContableId,
    string? Descripcion,
    Guid? AlmacenId,
    Guid? UnidadMedidaId,
    decimal? Cantidad,
    decimal? PrecioUnitario,
    decimal? PorcentajeDescuentoLinea,
    Guid? GrupoIvaProductoId,
    long Xmin) : IRequest<Result<LineaFacturaVentaBorradorResponse>>;

public sealed record DeleteLineaFacturaVentaBorradorCommand(Guid Id) : IRequest<Result>;
