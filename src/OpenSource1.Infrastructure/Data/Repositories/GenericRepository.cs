/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Linq.Expressions;
using Microsoft.EntityFrameworkCore;
using OpenSource1.Application.Data.Repositories;
using OpenSource1.Core.Abstractions;
using OpenSource1.Core.Common;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.Infrastructure.Data.Repositories;

public sealed class GenericRepository<TEntity>(ApplicationDbContext dbContext) : IGenericRepository<TEntity>
    where TEntity : class, IAggregateRoot
{
    private readonly DbSet<TEntity> _dbSet = dbContext.Set<TEntity>();

    public IQueryable<TEntity> Query(bool asTracking = false) =>
        asTracking ? _dbSet.AsQueryable() : _dbSet.AsNoTracking();

    public async Task<TEntity?> GetByIdAsync(object[] keyValues, CancellationToken cancellationToken = default) =>
        await _dbSet.FindAsync(keyValues, cancellationToken);

    public async Task<TEntity?> FirstOrDefaultAsync(
        Expression<Func<TEntity, bool>> predicate,
        bool asTracking = false,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(predicate);
        return await Query(asTracking).FirstOrDefaultAsync(predicate, cancellationToken);
    }

    public async Task<IReadOnlyList<TEntity>> ListAsync(
        Expression<Func<TEntity, bool>>? predicate = null,
        CancellationToken cancellationToken = default)
    {
        var query = Query();

        if (predicate is not null)
        {
            query = query.Where(predicate);
        }

        return await query.ToListAsync(cancellationToken);
    }

    public async Task<IReadOnlyList<TEntity>> ListRastreadasAsync(
        Expression<Func<TEntity, bool>> predicate,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(predicate);
        return await Query(asTracking: true).Where(predicate).ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<TEntity>> ListPagedAsync(
        Expression<Func<TEntity, bool>>? predicate,
        PageRequest paginacion,
        CancellationToken cancellationToken = default)
    {
        var pagina = paginacion.Normalizar();
        var query = Query();

        if (predicate is not null)
        {
            query = query.Where(predicate);
        }

        var total = await query.CountAsync(cancellationToken);
        var items = await query.Skip(pagina.Offset).Take(pagina.TamanoPagina).ToListAsync(cancellationToken);

        return new PagedResult<TEntity>(items, pagina.Pagina, pagina.TamanoPagina, total);
    }

    public async Task AddAsync(TEntity entity, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(entity);
        await _dbSet.AddAsync(entity, cancellationToken);
    }

    public void Update(TEntity entity)
    {
        ArgumentNullException.ThrowIfNull(entity);
        _dbSet.Update(entity);
    }

    public void EstablecerVersionOriginal(TEntity entity, long xmin)
    {
        ArgumentNullException.ThrowIfNull(entity);
        dbContext.Entry(entity).Property<uint>("xmin").OriginalValue = unchecked((uint)xmin);
    }

    public long ObtenerVersionActual(TEntity entity)
    {
        ArgumentNullException.ThrowIfNull(entity);
        return dbContext.Entry(entity).Property<uint>("xmin").CurrentValue;
    }

    public void Remove(TEntity entity)
    {
        ArgumentNullException.ThrowIfNull(entity);
        _dbSet.Remove(entity);
    }
}
