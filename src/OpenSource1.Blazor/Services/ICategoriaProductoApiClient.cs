/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.CategoriasProducto.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Blazor.Services;

public interface ICategoriaProductoApiClient
{
    Task<PagedResult<CategoriaProductoResponse>> ListAsync(CategoriaProductoSearchFilter? filter = null, PageRequest? paginacion = null, CancellationToken cancellationToken = default);

    /// <summary>Recorre todas las páginas del listado; alimenta el selector de categoría padre.</summary>
    Task<IReadOnlyList<CategoriaProductoResponse>> ListAllAsync(CancellationToken cancellationToken = default);

    Task<CategoriaProductoResponse?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
    Task<CategoriaProductoOperationResult> CreateAsync(CategoriaProductoInput input, CancellationToken cancellationToken = default);
    Task<CategoriaProductoOperationResult> UpdateAsync(Guid id, CategoriaProductoInput input, CancellationToken cancellationToken = default);
    Task<CategoriaProductoOperationResult> DeleteAsync(Guid id, CancellationToken cancellationToken = default);
}

public sealed record CategoriaProductoSearchFilter(string? Codigo, string? Nombre);

public sealed record CategoriaProductoInput(
    string Codigo, string Nombre, Guid? CategoriaPadreId);

public sealed record CategoriaProductoOperationResult(bool Succeeded, string Message, Guid? EntityId = null);
