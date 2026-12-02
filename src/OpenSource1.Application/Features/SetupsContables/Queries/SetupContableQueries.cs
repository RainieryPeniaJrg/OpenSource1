/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.SetupsContables.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.SetupsContables.Queries;

public sealed record GetSetupGeneralByIdQuery(Guid Id) : IRequest<Result<SetupGeneralResponse>>;

public sealed record ListSetupsGeneralQuery(SetupContableSearchCriteria Search, PageRequest Paginacion)
    : IRequest<Result<PagedResult<SetupGeneralResponse>>>;

public sealed record GetSetupIvaByIdQuery(Guid Id) : IRequest<Result<SetupIvaResponse>>;

public sealed record ListSetupsIvaQuery(SetupContableSearchCriteria Search, PageRequest Paginacion)
    : IRequest<Result<PagedResult<SetupIvaResponse>>>;

public sealed record GetSetupInventarioByIdQuery(Guid Id) : IRequest<Result<SetupInventarioResponse>>;

public sealed record ListSetupsInventarioQuery(SetupContableSearchCriteria Search, PageRequest Paginacion)
    : IRequest<Result<PagedResult<SetupInventarioResponse>>>;
