/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.CuentasContables.Dtos;
using OpenSource1.Application.Features.CuentasContables.Queries;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.CuentasContables.Handlers;

public sealed class GetCuentaContableByIdQueryHandler(ICuentaContableReadRepository readRepository)
    : IRequestHandler<GetCuentaContableByIdQuery, Result<CuentaContableResponse>>
{
    public async Task<Result<CuentaContableResponse>> Handle(GetCuentaContableByIdQuery request, CancellationToken cancellationToken)
    {
        var item = await readRepository.GetByIdAsync(request.Id, cancellationToken);

        return item is null
            ? Result<CuentaContableResponse>.Fallo(new Error(
                "cuenta_contable.no_encontrado", "No se encontró la cuenta contable solicitada.", "Id"))
            : Result<CuentaContableResponse>.Exito(item);
    }
}
