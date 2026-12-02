/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data.Common;

namespace OpenSource1.Application.Data;

/// <summary>
/// Posee la única conexión física del scope. EF Core y Dapper la comparten, de modo que
/// una transacción abierta aquí es visible para ambos.
/// </summary>
/// <summary>
/// También implementa <see cref="IDisposable"/> (además de <see cref="IAsyncDisposable"/>) para
/// soportar un <c>using</c> síncrono (p. ej. un <c>BackgroundService</c> o un scope creado fuera
/// de un contexto async). La implementación bloquea sobre el camino async: prefiera siempre
/// <see cref="IAsyncDisposable.DisposeAsync"/> cuando haya un contexto async disponible.
/// </summary>
public interface IDbSession : IAsyncDisposable, IDisposable
{
    DbConnection Connection { get; }
    DbTransaction? CurrentTransaction { get; }
    bool HayTransaccionActiva { get; }

    Task<IAsyncDisposable> BeginTransactionAsync(CancellationToken cancellationToken = default);
    Task CommitAsync(CancellationToken cancellationToken = default);
    Task RollbackAsync(CancellationToken cancellationToken = default);
    Task EnsureOpenAsync(CancellationToken cancellationToken = default);
}
