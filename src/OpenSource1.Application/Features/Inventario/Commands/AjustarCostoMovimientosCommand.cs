/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Inventario.Commands;

/// <summary>
/// Ejecuta la rutina "Ajustar costo movimientos" para los productos pendientes (<c>CostoAjustado = false</c>) o solo para
/// <paramref name="ProductoId"/>. Es un <see cref="IRequest{TResponse}"/> y NO un <c>ICommand</c> a propósito: el
/// <c>TransactionBehavior</c> lo envolvería en una única transacción, y la rutina abre y confirma una transacción POR
/// producto (un producto con un error no deshace los ya ajustados, y el bloqueo de cada producto dura lo mínimo).
/// </summary>
public sealed record AjustarCostoMovimientosCommand(Guid? ProductoId) : IRequest<Result<ResultadoAjusteCosto>>;
