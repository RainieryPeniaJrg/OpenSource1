/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Abstractions;
using OpenSource1.Application.Data.Repositories;

namespace OpenSource1.Application.Data.UnitOfWork;

public interface IUnitOfWork
{
    IGenericRepository<TEntity> Repository<TEntity>() where TEntity : class, IAggregateRoot;
    Task<int> SaveChangesAsync(CancellationToken cancellationToken = default);

    /// <summary>Indica si ya hay una transacción activa en la sesión subyacente.</summary>
    bool HayTransaccionActiva { get; }

    /// <summary>
    /// Abre una transacción (o se une a la activa si ya hay una) y la enrola en el
    /// <c>DbContext</c>, de modo que EF Core y Dapper comparten la misma transacción física.
    /// </summary>
    Task<IAsyncDisposable> BeginTransactionAsync(CancellationToken cancellationToken = default);

    /// <summary>Guarda los cambios pendientes y confirma la transacción activa.</summary>
    Task CommitAsync(CancellationToken cancellationToken = default);

    /// <summary>Deshace la transacción activa sin guardar los cambios pendientes.</summary>
    Task RollbackAsync(CancellationToken cancellationToken = default);
}
