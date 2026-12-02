/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.Productos.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Productos.Commands;

/// <summary>
/// Alta de producto. <c>CategoriaId</c> y <c>UnidadMedidaBaseId</c> son opcionales: si no vienen se usan la categoría
/// <c>GENERAL</c> y la unidad <c>UND</c> del catálogo. <c>CostoUnitario</c> nace en 0 y <c>CostoAjustado</c> en
/// <c>true</c> (no hay movimientos que ajustar): los mantiene el sistema y no forman parte del comando.
/// Los grupos contables (Task 5.3) son opcionales: <see langword="null"/> = el grupo semilla por defecto (BIENES / ITBIS18 /
/// GENERAL; queda null si esa semilla fue borrada). Si vienen, deben existir (400 <c>producto.grupo_invalido</c>).
/// </summary>
public sealed record CreateProductoCommand(
    string Codigo,
    string Nombre,
    decimal PrecioVenta,
    Guid? CategoriaId = null,
    Guid? UnidadMedidaBaseId = null,
    MetodoCosteo MetodoCosteo = MetodoCosteo.Promedio,
    decimal CostoEstandar = 0m,
    BloqueoProducto Bloqueado = BloqueoProducto.Ninguno,
    string? ImagePath = null,
    Guid? GrupoProductoId = null,
    Guid? GrupoIvaProductoId = null,
    Guid? GrupoInventarioId = null) : IRequest<Result<ProductoResponse>>, IDatosProducto;
