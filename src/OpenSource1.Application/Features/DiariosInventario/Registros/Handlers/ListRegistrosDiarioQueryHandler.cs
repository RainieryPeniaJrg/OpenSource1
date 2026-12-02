/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.DiariosInventario.Registros.Dtos;
using OpenSource1.Application.Features.DiariosInventario.Registros.Queries;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.DiariosInventario.Registros.Handlers;

public sealed class ListRegistrosDiarioQueryHandler(IRegistroDiarioReadRepository readRepository)
    : IRequestHandler<ListRegistrosDiarioQuery, Result<PagedResult<RegistroDiarioResponse>>>
{
    public Task<Result<PagedResult<RegistroDiarioResponse>>> Handle(ListRegistrosDiarioQuery request, CancellationToken cancellationToken) =>
        readRepository.ListAsync(request.LoteDiarioId, request.Paginacion, cancellationToken);
}
