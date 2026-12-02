/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Services.Inventario;

namespace OpenSource1.Application.Features.Productos.Queries;

/// <summary>
/// Existencia por almacén de un producto (Task 3.6), delegada en <see cref="IConsultaInventario.ExistenciasPorAlmacenAsync"/>:
/// solo trae los almacenes que tienen movimientos del producto. <see langword="null"/> = el producto no existe (404).
/// </summary>
public sealed record GetProductoExistenciasQuery(Guid ProductoId) : IRequest<IReadOnlyList<ExistenciaAlmacen>?>;
