/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Contabilidad.Commands;

/// <summary>
/// Ejecuta el batch "Postear costo de inventario a contabilidad" (Task 5.6) para todos los movimientos de valor pendientes o
/// solo los de <paramref name="ProductoId"/>. Es un <see cref="IRequest{TResponse}"/> y NO un <c>ICommand</c> a propósito: el
/// <c>TransactionBehavior</c> lo envolvería en una única transacción, y el batch abre y confirma una transacción POR
/// (producto, fecha) para que un producto sin setup no bloquee a los demás (mismo criterio que
/// <c>AjustarCostoMovimientosCommand</c>).
/// </summary>
public sealed record PostearCostoInventarioCommand(Guid? ProductoId) : IRequest<Result<ResultadoPosteoCostoInventario>>;
