/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.UnidadesMedida.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Blazor.Services;

public interface IUnidadMedidaApiClient
{
    Task<PagedResult<UnidadMedidaResponse>> ListAsync(UnidadMedidaSearchFilter? filter = null, PageRequest? paginacion = null, CancellationToken cancellationToken = default);

    /// <summary>Recorre todas las páginas del listado; alimenta el selector de unidad base del producto.</summary>
    Task<IReadOnlyList<UnidadMedidaResponse>> ListAllAsync(CancellationToken cancellationToken = default);

    Task<UnidadMedidaResponse?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
    Task<UnidadMedidaOperationResult> CreateAsync(UnidadMedidaInput input, CancellationToken cancellationToken = default);
    Task<UnidadMedidaOperationResult> UpdateAsync(Guid id, UnidadMedidaInput input, CancellationToken cancellationToken = default);
    Task<UnidadMedidaOperationResult> DeleteAsync(Guid id, CancellationToken cancellationToken = default);
}

public sealed record UnidadMedidaSearchFilter(string? Codigo, string? Nombre);

public sealed record UnidadMedidaInput(
    string Codigo, string Nombre, short Decimales);

public sealed record UnidadMedidaOperationResult(bool Succeeded, string Message, Guid? EntityId = null);
