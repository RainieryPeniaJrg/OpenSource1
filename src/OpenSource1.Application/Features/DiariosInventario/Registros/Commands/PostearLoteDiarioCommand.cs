/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.DiariosInventario.Registros.Commands;

/// <summary>
/// Registro (posteo) de un lote de diario en el libro de inventario (Task 4.3). Es un <see cref="IRequest{TResponse}"/>
/// y NO un <c>ICommand</c> a propósito: el handler abre y confirma él mismo UNA transacción de <c>IUnitOfWork</c> que
/// engloba el bloqueo del lote y sus líneas, la prevalidación, los bloqueos de producto, el número de la serie, los
/// movimientos, el <c>RegistroDiario</c> y el borrado lógico de las líneas.
/// <para>
/// DEBE ejecutarse fuera de cualquier transacción ya abierta: aunque <c>IUnitOfWork.BeginTransactionAsync</c> "se une"
/// a una transacción activa sin abrir una segunda, esa unión es un ámbito anidado que <b>no hace nada</b> al salir
/// (<c>DbSession.AmbitoAnidado.DisposeAsync</c>): un <c>return Fallo(...)</c> de este handler no deshace nada (el
/// rollback solo ocurre si el llamador exterior también lo hace) y un <c>CommitAsync</c> de este handler confirmaría
/// la transacción EXTERNA del llamador, no una propia. El handler comprueba
/// <see cref="IUnitOfWork.HayTransaccionActiva"/> al entrar y lanza si ya hay una activa: es la única forma de
/// garantizar su propia atomicidad.
/// </para>
/// </summary>
public sealed record PostearLoteDiarioCommand(Guid LoteDiarioId) : IRequest<Result<ResultadoRegistroLote>>;

/// <summary>
/// Resultado del registro: número asignado, movimientos de producto generados (una transferencia genera dos) y el rango
/// de <c>MovimientosProducto."Id"</c> (min/max).
/// </summary>
public sealed record ResultadoRegistroLote(string NumeroRegistro, int Movimientos, long DesdeMovimientoProducto, long HastaMovimientoProducto);
