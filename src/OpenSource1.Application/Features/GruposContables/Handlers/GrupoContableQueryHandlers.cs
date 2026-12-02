/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.GruposContables.Dtos;
using OpenSource1.Application.Features.GruposContables.Queries;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.GruposContables.Handlers;

public sealed class GetGrupoContableByIdQueryHandler(IGrupoContableReadRepository readRepository)
    : IRequestHandler<GetGrupoContableByIdQuery, Result<GrupoContableResponse>>
{
    public async Task<Result<GrupoContableResponse>> Handle(GetGrupoContableByIdQuery request, CancellationToken cancellationToken)
    {
        if (!TiposGrupoContable.EsValido(request.Tipo))
        {
            return Result<GrupoContableResponse>.Fallo(GrupoContableDespacho.ErrorTipoInvalido());
        }

        var item = await readRepository.GetByIdAsync(request.Tipo, request.Id, cancellationToken);
        return item is null
            ? Result<GrupoContableResponse>.Fallo(GrupoContableDespacho.ErrorNoEncontrado(request.Tipo))
            : Result<GrupoContableResponse>.Exito(item);
    }
}

public sealed class ListGruposContablesQueryHandler(IGrupoContableReadRepository readRepository)
    : IRequestHandler<ListGruposContablesQuery, Result<PagedResult<GrupoContableResponse>>>
{
    public Task<Result<PagedResult<GrupoContableResponse>>> Handle(ListGruposContablesQuery request, CancellationToken cancellationToken) =>
        TiposGrupoContable.EsValido(request.Tipo)
            ? readRepository.ListAsync(request.Tipo, request.Search, request.Paginacion, cancellationToken)
            : Task.FromResult(Result<PagedResult<GrupoContableResponse>>.Fallo(GrupoContableDespacho.ErrorTipoInvalido()));
}
