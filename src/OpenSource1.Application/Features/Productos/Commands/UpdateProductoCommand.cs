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
/// Modificación de un producto. Los campos <c>PrecioVenta</c>, <c>CategoriaId</c>, <c>UnidadMedidaBaseId</c>,
/// <c>MetodoCosteo</c>, <c>CostoEstandar</c> y <c>Bloqueado</c> tienen semántica de MODIFICACIÓN PARCIAL para que un PUT que no
/// los menciona no los pise con valores por defecto (p. ej. desbloquear en silencio un producto bloqueado o dejar su precio en 0):
/// <c>null</c> (ausente) = conservar el valor guardado; valor informado = se aplica. El handler fusiona con lo guardado y valida el
/// RESULTADO. <c>Codigo</c>, <c>Nombre</c> e <c>ImagePath</c> son de reemplazo completo. <c>CostoUnitario</c> y <c>CostoAjustado</c>
/// no forman parte del comando (los mantiene el sistema). <c>Stock</c> ya no existe (Task 3.6): la existencia se deriva del
/// libro de inventario y se modifica con diarios de inventario (Fase 4), no con este comando.
/// Los grupos contables (Task 5.3) <c>GrupoProductoId</c>, <c>GrupoIvaProductoId</c> y <c>GrupoInventarioId</c> también son "null =
/// conservar"; un valor informado que CAMBIA debe existir (400 <c>producto.grupo_invalido</c>). No hay forma de quitar un grupo
/// (<see cref="Guid.Empty"/> no existe como grupo y se rechaza igual): solo se sustituye.
/// </summary>
public sealed record UpdateProductoCommand(
    Guid Id,
    string Codigo,
    string Nombre,
    decimal? PrecioVenta,
    Guid? CategoriaId,
    Guid? UnidadMedidaBaseId,
    MetodoCosteo? MetodoCosteo,
    decimal? CostoEstandar,
    BloqueoProducto? Bloqueado,
    string? ImagePath = null,
    Guid? GrupoProductoId = null,
    Guid? GrupoIvaProductoId = null,
    Guid? GrupoInventarioId = null) : IRequest<Result<ProductoResponse>>;
